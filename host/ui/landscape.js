// An original, deterministic illustration. All drawing is local and resolution independent.
function drawLandscape(canvas, theme) {
  const w = (canvas.width = canvas.clientWidth),
    h = (canvas.height = canvas.clientHeight);
  const ctx = canvas.getContext("2d", { alpha: false, willReadFrequently: true });
  const night = theme === "night",
    blue = theme === "morning";
  const palette = night
    ? [
        "#13213e",
        "#415782",
        "#a18eaa",
        "#f9dda3",
        "#fbefda",
        "#9d89a5",
        "#574e76",
        "#403c61",
        "#2c365a",
        "#202949",
        "#141e37",
        "#0c152c",
        "#535e82",
        "#182746",
      ]
    : blue
      ? [
          "#abd2e6",
          "#ecf9fe",
          "#ffe6cf",
          "#f9bd77",
          "#fdfbf0",
          "#afc9d4",
          "#829eb6",
          "#6689a4",
          "#47758b",
          "#32576f",
          "#214158",
          "#143045",
          "#91c1ce",
          "#44758c",
        ]
      : [
          "#f9e6d7",
          "#fff1dc",
          "#ffc29a",
          "#f75a39",
          "#fff5df",
          "#e79779",
          "#a97177",
          "#825d70",
          "#554d69",
          "#343956",
          "#1e2c46",
          "#142239",
          "#efa681",
          "#75566a",
        ];
  const [sky, air, haze, sun, snow, far, fuji, mid, near, dark, pine, ink, water, deep] = palette;
  let seed = 1173;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  function gradient(y1, y2, ...colors) {
    const g = ctx.createLinearGradient(0, y1 * h, 0, y2 * h);
    colors.forEach((c, i) => g.addColorStop(i / (colors.length - 1), c));
    return g;
  }
  function box(x, y, b, d, c) {
    ctx.fillStyle = c;
    ctx.fillRect(x * w, y * h, b * w, d * h);
  }
  function shape(points, color) {
    ctx.fillStyle = color;
    ctx.beginPath();
    for (const [x, y] of points) ctx.lineTo(x * w, y * h);
    ctx.closePath();
    ctx.fill();
  }
  function disc(x, y, r, c) {
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.arc(x * w, y * h, r, 0, Math.PI * 2);
    ctx.fill();
  }
  box(0, 0, 1, 1, gradient(0, 0.79, sky, air, haze));
  if (night) for (let i = 0; i < 180; i++) disc(random(), random() * 0.54, random() * 1.05, "#fffbec99");
  const sx = w < 850 ? 0.86 : 0.831,
    sy = 0.528,
    sr = Math.min(w * 0.068, h * 0.116);
  const glow = ctx.createRadialGradient(w * sx, h * sy, sr * 0.4, w * sx, h * sy, sr * 3.3);
  glow.addColorStop(0, night ? "#ffe4b237" : "#ffd8a9bb");
  glow.addColorStop(1, "#ffcc8d00");
  box(0, 0, 1, 1, glow);
  disc(sx, sy, sr, gradient(sy - sr / h, sy + sr / h, sun, night ? snow : blue ? "#ffdda8" : "#ff9460"));
  function cloud(x, y, width, opacity) {
    ctx.globalAlpha = opacity;
    for (let j = 0; j < 13; j++) {
      const dx = random() * 0.52,
        dy = random() * 0.019;
      box(x + dx * width, y + dy, (1 - dx) * width * random(), 0.0008 + random() * 0.003, snow);
    }
    ctx.globalAlpha = 1;
  }
  cloud(-0.095, 0.36, 0.32, 0.41);
  cloud(0.7, 0.535, 0.35, 0.55);
  cloud(0.73, 0.569, 0.18, 0.36);
  cloud(0.052, 0.435, 0.15, 0.5);
  cloud(0.86, 0.31, 0.26, 0.44);
  cloud(0.26, 0.625, 0.18, 0.43);
  function ridge(nodes, color, noise = 0.01, trees = 0) {
    const path = [];
    let jitter = 0;
    for (let i = 1; i < nodes.length; i++) {
      const [x1, y1] = nodes[i - 1],
        [x2, y2] = nodes[i],
        n = Math.max(2, Math.ceil((w * (x2 - x1)) / 2));
      for (let j = 0; j < n; j++) {
        jitter = jitter * 0.79 + (random() - 0.5) * noise;
        const x = x1 + ((x2 - x1) * j) / n,
          y = y1 + ((y2 - y1) * j) / n + jitter;
        path.push([x, y]);
        if (trees && random() > 0.44) fir(x, y + 0.005, trees * (0.23 + 0.82 * random()), color);
      }
    }
    path.push(nodes.at(-1), [nodes.at(-1)[0], 1], [nodes[0][0], 1]);
    shape(path, color);
  }
  function fir(x, y, size, col) {
    const half = ((size * h) / w) * 0.19;
    const edge = [];
    for (let j = 1; j <= 8; j++) {
      const r = half * (0.2 + j * 0.095) * (0.72 + 0.44 * random());
      edge.push([x - r, y - size * (1 - j * 0.108)], [x - r * 0.46, y - size * (1 - j * 0.092)]);
    }
    shape(
      [
        [x, y - size],
        ...edge,
        [x - half * 0.09, y - size * 0.12],
        [x - half * 0.08, y],
        [x + half * 0.08, y],
        [x + half * 0.08, y - size * 0.12],
        ...edge.reverse().map(([px, py]) => [2 * x - px, py]),
      ],
      col,
    );
  }
  ridge(
    [
      [0, 0.54],
      [0.14, 0.67],
      [0.32, 0.632],
      [0.44, 0.687],
      [0.59, 0.617],
      [0.66, 0.643],
      [0.755, 0.57],
      [0.82, 0.61],
      [0.94, 0.48],
      [1, 0.42],
    ],
    gradient(0.52, 0.75, far, haze),
    0.005,
  );
  // Broken snow cap and the long slopes of Fuji.
  const foot = [
    [0, 0.67],
    [0.064, 0.626],
    [0.113, 0.573],
    [0.147, 0.528],
    [0.173, 0.48],
    [0.191, 0.477],
    [0.203, 0.481],
    [0.229, 0.532],
    [0.271, 0.591],
    [0.306, 0.63],
    [0.389, 0.685],
    [0.48, 0.73],
  ];
  ridge(foot, gradient(0.47, 0.74, fuji, far), 0.0022);
  shape(
    [
      [0.108, 0.58],
      [0.146, 0.528],
      [0.173, 0.48],
      [0.191, 0.477],
      [0.203, 0.481],
      [0.229, 0.532],
      [0.273, 0.595],
      [0.24, 0.559],
      [0.247, 0.584],
      [0.211, 0.526],
      [0.22, 0.553],
      [0.196, 0.514],
      [0.217, 0.57],
      [0.188, 0.525],
      [0.174, 0.554],
      [0.18, 0.521],
      [0.144, 0.58],
      [0.155, 0.548],
      [0.121, 0.588],
      [0.146, 0.549],
    ],
    snow,
  );
  shape(
    [
      [0.17, 0.483],
      [0.186, 0.489],
      [0.169, 0.524],
      [0.174, 0.502],
      [0.149, 0.538],
    ],
    fuji + "82",
  );
  shape(
    [
      [0.202, 0.487],
      [0.233, 0.582],
      [0.254, 0.613],
      [0.214, 0.564],
    ],
    haze + "99",
  );
  cloud(0.002, 0.603, 0.28, 0.38);
  ridge(
    [
      [0, 0.544],
      [0.042, 0.564],
      [0.132, 0.654],
      [0.217, 0.627],
      [0.31, 0.679],
      [0.413, 0.704],
      [0.54, 0.664],
      [0.62, 0.705],
      [0.71, 0.653],
      [0.77, 0.678],
      [0.866, 0.62],
      [1, 0.52],
    ],
    gradient(0.54, 0.77, mid, far),
    0.006,
  );
  ridge(
    [
      [0, 0.592],
      [0.12, 0.681],
      [0.18, 0.69],
      [0.254, 0.726],
      [0.31, 0.7],
      [0.41, 0.731],
      [0.52, 0.714],
      [0.6, 0.735],
      [0.745, 0.681],
      [0.785, 0.699],
      [0.84, 0.677],
      [0.95, 0.558],
      [1, 0.547],
    ],
    gradient(0.58, 0.77, near, mid),
    0.004,
    0.012,
  );
  const horizon = 0.758;
  box(0, horizon, 1, 0.25, gradient(horizon, 1, water, deep));
  for (let i = 0; i < 720; i++) {
    const d = random() ** 1.6;
    const x = random(),
      y = horizon + d * 0.246;
    ctx.globalAlpha = random() * 0.38;
    box(x, y, 0.004 + random() * 0.083, 0.0006 + random() * 0.0013, d < 0.42 ? snow : near);
  }
  for (let i = 0; i < 165; i++) {
    const d = random(),
      x = 0.64 + (random() - 0.5) * (0.19 + d * 0.37);
    ctx.globalAlpha = random() * 0.65;
    box(x, horizon + d * 0.24, random() * 0.043, 0.0018, snow);
  }
  ctx.globalAlpha = 1;
  function shoreline(nodes, base, color, trees) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, w, h * base);
    ctx.clip();
    ridge(nodes, color, 0.0035, trees);
    ctx.restore();
    box(nodes[0][0], base, nodes.at(-1)[0] - nodes[0][0], 0.002, color);
  }
  shoreline(
    [
      [0, 0.593],
      [0.065, 0.637],
      [0.109, 0.684],
      [0.174, 0.715],
      [0.29, 0.746],
      [0.34, 0.766],
      [0.4, 0.766],
      [0.46, 0.79],
    ],
    0.79,
    dark,
    0.024,
  );
  shoreline(
    [
      [0.677, 0.772],
      [0.77, 0.751],
      [0.839, 0.708],
      [0.878, 0.706],
      [0.96, 0.634],
      [1, 0.642],
    ],
    0.772,
    dark,
    0.025,
  );
  shoreline(
    [
      [0, 0.7],
      [0.08, 0.739],
      [0.136, 0.795],
      [0.261, 0.809],
      [0.322, 0.835],
    ],
    0.835,
    pine,
    0.052,
  );
  shoreline(
    [
      [0.731, 0.858],
      [0.8, 0.837],
      [0.853, 0.805],
      [0.9, 0.757],
      [1, 0.709],
    ],
    0.858,
    pine,
    0.048,
  );
  // A tiny torii and its reflection on the lake.
  function torii(x, y, z, col) {
    const dx = (z * h) / w;
    for (const a of [-0.31, 0.25]) box(x + dx * a, y - z * 0.86, dx * 0.06, z * 0.86, col);
    box(x - dx * 0.45, y - z * 0.68, dx * 0.9, z * 0.047, col);
    box(x - dx * 0.035, y - z * 0.84, dx * 0.07, z * 0.16, col);
    shape(
      [
        [x - dx * 0.62, y - z],
        [x - dx * 0.39, y - z * 0.955],
        [x + dx * 0.39, y - z * 0.955],
        [x + dx * 0.62, y - z],
        [x + dx * 0.54, y - z * 0.89],
        [x + dx * 0.39, y - z * 0.86],
        [x - dx * 0.39, y - z * 0.86],
        [x - dx * 0.54, y - z * 0.89],
      ],
      col,
    );
  }
  torii(0.628, 0.83, 0.077, dark);
  ctx.save();
  ctx.translate(0, 1.663 * h);
  ctx.scale(1, -1);
  ctx.globalAlpha = 0.22;
  torii(0.628, 0.83, 0.056, dark);
  ctx.restore();
  for (let j = 0; j < 16; j++)
    box(0.604 + random() * 0.04, 0.833 + random() * 0.052, 0.006 + random() * 0.023, 0.0015, water);
  for (const [x, y, size] of [
    [0.7, 0.455, 0.98],
    [0.727, 0.417, 0.64],
    [0.74, 0.472, 0.53],
    [0.68, 0.435, 0.51],
    [0.762, 0.439, 0.36],
  ]) {
    const a = size * 0.011,
      b = (a * w) / h;
    if (w < 900 || h < 575) continue;
    ctx.save();
    ctx.translate(w * 0.129, -h * 0.142);
    shape(
      [
        [x - a, y - b * 0.32],
        [x - a * 0.45, y - b * 0.3],
        [x, y],
        [x + a * 0.35, y - b * 0.46],
        [x + a, y - b * 0.64],
        [x + a * 0.45, y - b * 0.3],
        [x, y + b * 0.16],
        [x - a * 0.46, y - b * 0.17],
      ],
      dark,
    );
    ctx.restore();
  }
  ridge(
    [
      [0, 0.77],
      [0.064, 0.847],
      [0.145, 0.896],
      [0.22, 0.911],
      [0.31, 0.971],
      [0.41, 1.015],
      [0.574, 0.965],
      [0.66, 0.989],
      [0.75, 0.926],
      [0.83, 0.917],
      [0.92, 0.843],
      [1, 0.78],
    ],
    ink,
    0.006,
    0.047,
  );
  for (let i = 0; i < 60; i++) {
    const x = random() * 0.205,
      y = 0.872 + x * 0.59;
    fir(x, y, (0.23 - x) * (0.24 + 0.92 * random()), ink);
    fir(1 - x, y, (0.234 - x) * (0.23 + 1.21 * random()), ink);
  }
  fir(0.032, 0.89, 0.31, ink);
  fir(0.953, 0.886, 0.278, ink);
  fir(0.989, 0.87, 0.367, ink);
  // Light paper grain.
  const pixels = ctx.getImageData(0, 0, w, h);
  for (let i = 0; i < pixels.data.length; i += 4) {
    const v = (random() - 0.5) * 6;
    for (let j = 0; j < 3; j++) pixels.data[i + j] += v;
  }
  ctx.putImageData(pixels, 0, 0);
}
