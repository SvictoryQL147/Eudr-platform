export default function MapLegend() {
  const items = [
    ["#7CC49A", "Low risk"],
    ["#E3B04B", "Needs evidence"],
    ["#E07A66", "High risk / invalid"],
    ["#9AAEA3", "Not screened"],
  ];
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {items.map(([c, l]) => (
        <span key={l} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border" style={{ background: c, borderColor: c }} /> {l}
        </span>
      ))}
    </div>
  );
}
