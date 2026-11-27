"""
The written risk assessment for a shipment (EUDR Article 10) and the
mitigation steps taken (Article 11).

A readiness score is not a risk assessment: the regulation asks the
operator to look at a list of criteria, write down what they found, take
steps where risk isn't negligible, and conclude. The importer files the
statement, but they will ask the exporter for exactly this record.

CRITERIA follows the Article 10(2) list in plain words. build_draft()
pre-fills each one from what Ala Trace already knows (checks, screening,
GeoJSON check, boundary walks, chain of custody) so the reviewer starts
from evidence, not a blank form. The reviewer still decides every level
and signs; nothing here concludes on their behalf.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import core as models

# (id, title, what to consider) — paraphrasing Article 10(2) EUDR
CRITERIA: list[tuple[str, str, str]] = [
    ("country_risk", "Country and region risk",
     "The Commission's country classification for the country of production (and region, if classified), "
     "and whether forests remain in the sourcing area."),
    ("deforestation", "Deforestation and forest degradation",
     "Satellite screening of every plot against forest cover at 31 December 2020 and clearing since."),
    ("geolocation", "Plot geolocation",
     "Every plot mapped, the boundaries plausible, and the GeoJSON accepted by the EU Information System."),
    ("mixing", "Mixing with product of unknown origin",
     "Whether volumes could include product from unmapped farms: weighed collections, batch balances, yields."),
    ("legality", "Legal production",
     "Land use rights, permits and other laws of the country of production (land tenure documents on file)."),
    ("indigenous_peoples", "Indigenous peoples and customary land",
     "Presence of indigenous peoples or customary land claims in the area, and their free, prior and informed consent."),
    ("supply_chain_complexity", "Supply chain complexity",
     "How many hands the product passed through between farm and export, and whether each step is recorded."),
    ("supplier_history", "Supplier history",
     "Past non-compliance, complaints or substantiated concerns about the suppliers or aggregators involved."),
    ("corruption_documents", "Corruption and document reliability",
     "Corruption, document falsification or weak law enforcement in the sourcing area."),
    ("human_rights_conflict", "Human rights, conflict and sanctions",
     "Human rights abuses, armed conflict or sanctions affecting the sourcing area."),
    ("certification", "Complementary information",
     "Certification or third-party verification, and how far it actually covers these plots and this shipment."),
]
CRITERION_IDS = {c[0] for c in CRITERIA}


def _latest_findings(db: Session, shipment_id: str) -> list[models.ComplianceFinding]:
    latest = (
        db.query(models.ComplianceAssessment)
        .filter(models.ComplianceAssessment.shipment_id == shipment_id)
        .order_by(models.ComplianceAssessment.computed_at.desc())
        .first()
    )
    if latest is None:
        return []
    return [f for f in latest.findings if f.status != models.FindingStatus.WAIVED]


def build_draft(shipment: models.Shipment, db: Session) -> dict:
    from app.services.evidence_pack import _chain, _current_screenings, _eu_check, build_geojson

    batches, ces, farms = _chain(shipment, db)
    open_rules: dict[str, int] = {}
    for f in _latest_findings(db, str(shipment.id)):
        open_rules[f.rule_id] = open_rules.get(f.rule_id, 0) + 1

    def has(*rules):
        return sum(open_rules.get(r, 0) for r in rules)

    screened = _current_screenings(db, farms)
    mapped = [f for f in farms.values() if f.polygon is not None]
    risks = [s.risk for s in screened.values()]
    geo_check = _eu_check(build_geojson(shipment, db))
    walks = {}
    if farms:
        rows = (
            db.query(models.BoundaryWalk)
            .filter(models.BoundaryWalk.farm_id.in_(list(farms.keys())))
            .all()
        )
        for w in rows:
            if w.verdict == "verified":
                walks[str(w.farm_id)] = True
    tenure_docs = has("farmer.missing_land_tenure")

    s: dict[str, tuple[str, str]] = {}
    # Country: Ala Trace doesn't decide this; standard is the cautious default
    s["country_risk"] = ("medium", "")
    if not farms:
        s["deforestation"] = ("high", "No plots are linked to this shipment yet.")
    elif any(r in ("high",) for r in risks) or has("farm.deforestation_risk"):
        n = has("farm.deforestation_risk")
        s["deforestation"] = ("high", f"{n} plot(s) not screened low risk with real satellite data.")
    elif len(screened) < len(mapped) or has("farm.deforestation_demo_result"):
        s["deforestation"] = ("medium", f"{len(screened)} of {len(mapped)} mapped plots screened for their current boundary.")
    else:
        s["deforestation"] = ("low", f"All {len(mapped)} plots screened low risk for their current boundary.")

    unmapped = len(farms) - len(mapped)
    geo_bits = []
    if unmapped:
        geo_bits.append(f"{unmapped} plot(s) not mapped")
    if not geo_check["passes"]:
        geo_bits.append(f"GeoJSON fails the EU check ({len(geo_check['errors'])} problem(s))")
    if has("farm.invalid_polygon_geometry", "farm.implausible_polygon_area", "farm.duplicate_farm_geometry"):
        geo_bits.append("boundary problems flagged by the checks")
    walked = sum(1 for fid in farms if walks.get(fid))
    walk_note = f" {walked} of {len(farms)} boundaries verified by a GPS walk." if farms else ""
    s["geolocation"] = (
        ("high" if unmapped or not geo_check["passes"] else "medium") if geo_bits else "low",
        ("; ".join(geo_bits) + "." if geo_bits else "All plots mapped and the GeoJSON passes the EU check.") + walk_note,
    )

    mix = has("batch.quantity_mismatch", "batch.input_farm_not_verified", "batch.missing_inputs",
              "collection.weight_exceeds_harvest", "harvest.implausible_yield", "collection.missing_location",
              "shipment.traceability_incomplete")
    s["mixing"] = (
        ("high" if mix > 2 else "medium") if mix else "low",
        f"{mix} open check(s) on volumes, yields or collection records." if mix
        else f"{len(ces)} collection(s) weighed and linked to mapped farms; batch balances and yields pass.",
    )
    s["legality"] = (
        "medium" if tenure_docs else "low",
        f"{tenure_docs} farmer(s) without a land tenure document on file." if tenure_docs
        else "Every farmer has a land tenure document on file. Check other laws that apply (permits, labour, tax).",
    )
    s["indigenous_peoples"] = ("medium", "")
    hops = len(batches)
    s["supply_chain_complexity"] = (
        "low" if hops <= 3 else "medium",
        f"Farm → collection → {hops} batch(es) → shipment, every step recorded." if hops
        else "No batches linked yet.",
    )
    s["supplier_history"] = ("low", "")
    doc_open = has("document.expired", "farmer.missing_id_document")
    s["corruption_documents"] = ("medium", f"{doc_open} open check(s) on expired or missing ID documents." if doc_open else "")
    s["human_rights_conflict"] = ("low", "")
    s["certification"] = ("low", "")

    sug = {
        "country_risk": "Country of production classified as {country_risk} risk in the Commission's country list "
                        "(checked on the Commission's EUDR website); {due_diligence}.",
        "indigenous_peoples": "No indigenous peoples or customary land claims known for these plots; land use agreed with "
                              "the landholders and community heads (land documents on file).",
        "supplier_history": "No past complaints, non-compliance or substantiated concerns known for these farmers, "
                            "aggregators or the cooperative.",
        "corruption_documents": "Farmer IDs and land documents are on file for every farmer and were checked by the field "
                                "agent; no signs of altered or falsified documents.",
        "human_rights_conflict": "No known human rights abuses, armed conflict or sanctions affecting the sourcing communities.",
        "certification": "No certification relied on; the conclusion rests on the mapped plots, satellite screening and the "
                         "records in this pack.",
    }
    return {
        "country_risk": "standard",
        "criteria": [
            {"criterion": cid, "title": title, "guidance": guide, "suggested_level": s[cid][0],
             # What Ala Trace knows from the records (empty when it has nothing)
             "evidence": s[cid][1],
             # Suggested wording where the records can't say; the reviewer must check it before using it
             "suggestion": sug.get(cid, "")}
            for cid, title, guide in CRITERIA
        ],
        "facts": {
            "plots": len(farms),
            "mapped_plots": len(mapped),
            "screened_plots": len(screened),
            "walk_verified_plots": walked,
            "geojson_passes_eu_check": geo_check["passes"],
            "open_findings": sum(open_rules.values()),
        },
    }


def validate(payload) -> str | None:
    """Returns why the assessment can't be saved as it stands, or None."""
    seen = [r.criterion for r in payload.risks]
    unknown = [c for c in seen if c not in CRITERION_IDS]
    if unknown:
        return f"Unknown criterion: {unknown[0]}"
    missing = CRITERION_IDS - set(seen)
    if missing:
        return "Give a level for every criterion (missing: " + ", ".join(sorted(missing)) + ")"
    unexplained = [r.criterion for r in payload.risks if len(r.note.strip()) < 10]
    if unexplained:
        return "Write a finding for every criterion; an empty row isn't evidence (missing: " + ", ".join(unexplained) + ")"
    if payload.conclusion == "negligible":
        high = [r.criterion for r in payload.risks if r.level == "high"]
        if high and not any(m.done for m in payload.mitigation):
            return ("Risk can't be concluded negligible while criteria are rated high ("
                    + ", ".join(high) + ") with no mitigation step done. Record what was done, or conclude not negligible.")
        if payload.country_risk == "high" and not any(m.done for m in payload.mitigation):
            return "Sourcing from a high risk country needs at least one completed mitigation step before concluding negligible."
    return None
