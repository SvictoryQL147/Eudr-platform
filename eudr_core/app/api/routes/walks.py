"""
WalkProof inside Ala Trace: record a field agent's GPS walk of a farm's
boundary and check it against the drawn plot (services/walkproof.py).

Two ways in:
  POST /api/v1/farms/{id}/walks         JSON points, for the field app
  POST /api/v1/farms/{id}/walks/upload  a .gpx or .geojson file

Walks never change the readiness score; they are shown on the farm and in
the evidence pack.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.permissions import writes_require
from app.services.deforestation import polygon_hash
from app.services.walk_tracks import MAX_POINTS, TrackError, parse_track_file
from app.services.walkproof import TrackPoint, verify_walk

router = APIRouter(prefix="/api/v1", tags=["walkproof"], dependencies=[writes_require("records.write")])

MAX_FILE_BYTES = 5 * 1024 * 1024


class WalkPointIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    t: datetime | None = None
    accuracy_m: float | None = Field(default=None, ge=0, le=10_000)


class WalkIn(BaseModel):
    points: list[WalkPointIn] = Field(min_length=3, max_length=MAX_POINTS)
    agent_user_id: str | None = None
    mock_location: bool | None = None
    step_count: int | None = Field(default=None, ge=0, le=10_000_000)


class WalkCheckOut(BaseModel):
    id: str
    label: str
    status: str
    detail: str


class WalkOut(BaseModel):
    id: str
    farm_id: str
    verdict: str
    summary: str
    source: str
    recorded_by_name: str | None
    agent_user_id: str | None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
    point_count: int
    overlap_ratio: float
    closure_gap_m: float
    mean_deviation_m: float
    perimeter_coverage: float
    walked_distance_m: float
    duration_s: float | None
    median_accuracy_m: float | None
    checks: list[WalkCheckOut]
    current_boundary: bool = True
    track: list[list] | None = None  # [[lon, lat, time|null, accuracy|null]], detail only


def _out(w: models.BoundaryWalk, farm: models.Farm, with_track: bool = False) -> WalkOut:
    return WalkOut(
        id=str(w.id), farm_id=str(w.farm_id), verdict=w.verdict, summary=w.summary, source=w.source,
        recorded_by_name=w.recorded_by_name, agent_user_id=w.agent_user_id, started_at=w.started_at,
        ended_at=w.ended_at, created_at=w.created_at, point_count=w.point_count,
        overlap_ratio=w.overlap_ratio, closure_gap_m=w.closure_gap_m, mean_deviation_m=w.mean_deviation_m,
        perimeter_coverage=w.perimeter_coverage, walked_distance_m=w.walked_distance_m, duration_s=w.duration_s,
        median_accuracy_m=w.median_accuracy_m, checks=w.checks,
        current_boundary=polygon_hash(farm) == w.polygon_hash,
        track=w.track if with_track else None,
    )


def _record(db: Session, farm: models.Farm, user: models.User, source: str, points: list[TrackPoint],
            agent_user_id: str | None, mock_location: bool | None, step_count: int | None,
            client_ref: str | None = None) -> models.BoundaryWalk:
    if farm.polygon is None:
        raise HTTPException(status_code=422, detail="Map this farm's boundary before checking a walk against it")
    if agent_user_id:
        get_owned(db, models.User, agent_user_id, user, "Agent")
    boundary = [(lat, lon) for lon, lat in to_shape(farm.polygon).exterior.coords]
    try:
        result = verify_walk(points, boundary, mock_location=mock_location, step_count=step_count)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    times = [p.t for p in points if p.t is not None]
    walk = models.BoundaryWalk(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        agent_user_id=agent_user_id or None,
        recorded_by_name=user.name,
        source=source,
        started_at=min(times) if times else None,
        ended_at=max(times) if times else None,
        point_count=len(points),
        track=[[p.lon, p.lat, p.t.isoformat() if p.t else None, p.accuracy_m] for p in points],
        polygon_hash=polygon_hash(farm),
        verdict=result.verdict,
        summary=result.summary,
        overlap_ratio=result.overlap_ratio,
        closure_gap_m=result.closure_gap_m,
        mean_deviation_m=result.mean_deviation_m,
        perimeter_coverage=result.perimeter_coverage,
        walked_distance_m=result.walked_distance_m,
        duration_s=result.duration_s,
        median_accuracy_m=result.median_accuracy_m,
        mock_location=mock_location,
        step_count=step_count,
        checks=[c.__dict__ for c in result.checks],
        client_ref=client_ref,
    )
    db.add(walk)
    db.commit()
    db.refresh(walk)
    return walk


@router.post("/farms/{farm_id}/walks", response_model=WalkOut, status_code=status.HTTP_201_CREATED)
def record_walk(farm_id: str, payload: WalkIn, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Record a walk sent as GPS points (the field app's route)."""
    farm = get_owned(db, models.Farm, farm_id, user, "Farm")
    points = [TrackPoint(p.lat, p.lon, p.t, p.accuracy_m) for p in payload.points]
    walk = _record(db, farm, user, "app", points, payload.agent_user_id, payload.mock_location, payload.step_count)
    return _out(walk, farm)


@router.post("/farms/{farm_id}/walks/upload", response_model=WalkOut, status_code=status.HTTP_201_CREATED)
async def upload_walk(
    farm_id: str,
    file: UploadFile = File(...),
    agent_user_id: str | None = Form(default=None),
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record a walk from a .gpx or .geojson file exported by a GPS app."""
    farm = get_owned(db, models.Farm, farm_id, user, "Farm")
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 5 MB")
    try:
        source, points = parse_track_file(file.filename or "", data)
    except TrackError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    walk = _record(db, farm, user, source, points, agent_user_id, None, None)
    return _out(walk, farm)


@router.get("/farms/{farm_id}/walks", response_model=list[WalkOut])
def list_walks(farm_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every walk of this farm's boundary, newest first."""
    farm = get_owned(db, models.Farm, farm_id, user, "Farm")
    rows = (
        db.query(models.BoundaryWalk)
        .filter(models.BoundaryWalk.farm_id == farm.id)
        .order_by(models.BoundaryWalk.created_at.desc())
        .all()
    )
    return [_out(w, farm) for w in rows]


@router.get("/walks/{walk_id}", response_model=WalkOut)
def get_walk(walk_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """One walk, with its GPS track."""
    walk = get_owned(db, models.BoundaryWalk, walk_id, user, "Walk")
    farm = db.get(models.Farm, walk.farm_id)
    return _out(walk, farm, with_track=True)
