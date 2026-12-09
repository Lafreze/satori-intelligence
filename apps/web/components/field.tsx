// A decorative wireframe surface generated from two Gaussian peaks.
// Fixed projection keeps the illustration deterministic on the server.
function point(x: number, y: number): string {
  const z =
    94 * Math.exp(-((x - 0.62) ** 2 / 0.14 + (y + 0.24) ** 2 / 0.28)) +
    108 * Math.exp(-((x + 0.33) ** 2 / 0.24 + (y - 0.17) ** 2 / 0.17));
  return [
    (195 + x * 142 + y * 70).toFixed(1),
    (150 + y * 54 - x * 24 - z).toFixed(1),
  ].join(",");
}
export function Field() {
  const lines: string[] = [];
  for (let i = 0; i <= 44; i++) {
    const fixed = i / 22 - 1;
    for (const horizontal of [true, false]) {
      lines.push(
        Array.from({ length: 69 }, (_, j) => {
          const step = j / 34 - 1;
          return point(horizontal ? step : fixed, horizontal ? fixed : step);
        }).join(" "),
      );
    }
  }
  return (
    <svg
      className="field"
      viewBox="-28 -8 455 238"
      aria-hidden="true"
      fill="none"
    >
      <g stroke="currentColor" strokeWidth=".72">
        {lines.map((points, i) => (
          <polyline key={i} points={points} />
        ))}
      </g>
    </svg>
  );
}
