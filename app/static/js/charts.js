(function () {
  "use strict";

  const COLORS = ["#0f8f7a", "#e76f51", "#e0a13d", "#5b7bb4", "#8d5d9c", "#3f9fb4", "#4b9d72", "#d9822b"];
  const GRID = "#e8eef0";
  const MUTED = "#6d7d87";

  function prep(canvas) {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(rect.width * dpr));
    canvas.height = Math.max(1, Math.round(rect.height * dpr));
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, rect.width, rect.height);
    return { ctx, w: rect.width, h: rect.height };
  }

  function truncate(text, max) {
    return text.length > max ? text.slice(0, max - 1) + "…" : text;
  }

  function drawPie(canvas, items, options) {
    const { ctx, w, h } = prep(canvas);
    options = options || {};
    const total = items.reduce((s, it) => s + (it.value || 0), 0);
    const cx = w / 2;
    const cy = h / 2;
    const radius = Math.min(w, h) / 2 - 12;
    if (!total || radius <= 10) {
      ctx.fillStyle = MUTED;
      ctx.font = "13px Microsoft YaHei";
      ctx.textAlign = "center";
      ctx.fillText("暂无数据", cx, cy);
      return;
    }
    let angle = -Math.PI / 2;
    items.forEach((item, i) => {
      const slice = (item.value / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, radius, angle, angle + slice);
      ctx.closePath();
      ctx.fillStyle = COLORS[i % COLORS.length];
      ctx.fill();
      angle += slice;
    });
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 0.58, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.fillStyle = "#20303a";
    ctx.font = "700 22px Microsoft YaHei";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(total), cx, cy - 7);
    ctx.fillStyle = MUTED;
    ctx.font = "12px Microsoft YaHei";
    ctx.fillText(options.centerText || "总数", cx, cy + 16);
  }

  function drawBar(canvas, labels, values, options) {
    const { ctx, w, h } = prep(canvas);
    options = options || {};
    const horizontal = !!options.horizontal;
    const max = Math.max(...values, 1);
    const bottom = 34;
    const top = 18;
    const left = horizontal ? 78 : 42;
    const right = 14;
    const plotW = w - left - right;
    const plotH = h - top - bottom;
    ctx.strokeStyle = GRID;
    ctx.fillStyle = MUTED;
    ctx.font = "11px Microsoft YaHei";
    ctx.textBaseline = "middle";
    for (let i = 0; i <= 4; i++) {
      const y = top + plotH - (i / 4) * plotH;
      ctx.beginPath();
      ctx.moveTo(left, y);
      ctx.lineTo(w - right, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(String(Math.round((i / 4) * max)), left - 6, y);
    }
    const gap = horizontal ? 8 : Math.max(4, plotW / values.length * 0.25);
    const barW = horizontal ? Math.max(8, Math.min(26, plotH / values.length * 0.55)) : (plotW - gap * (values.length + 1)) / values.length;
    values.forEach((value, i) => {
      const color = COLORS[i % COLORS.length];
      const ratio = value / max;
      if (horizontal) {
        const y = top + (plotH / values.length) * i + (plotH / values.length - barW) / 2;
        const bw = Math.max(2, ratio * plotW);
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(left, y, bw, barW, [0, 4, 4, 0]);
        ctx.fill();
        ctx.fillStyle = "#20303a";
        ctx.textAlign = "right";
        ctx.fillText(truncate(labels[i], 7), left - 8, y + barW / 2);
        ctx.fillStyle = MUTED;
        ctx.textAlign = "left";
        ctx.fillText(String(value), left + bw + 6, y + barW / 2);
      } else {
        const x = left + gap + i * (barW + gap);
        const bh = Math.max(2, ratio * plotH);
        const y = top + plotH - bh;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(x, y, barW, bh, [4, 4, 0, 0]);
        ctx.fill();
        ctx.fillStyle = "#20303a";
        ctx.textAlign = "center";
        ctx.save();
        ctx.translate(x + barW / 2, h - 12);
        if (labels[i].length > 5) {
          ctx.rotate(-Math.PI / 7);
          ctx.fillText(truncate(labels[i], 10), 0, 0);
        } else {
          ctx.fillText(labels[i], 0, 0);
        }
        ctx.restore();
        ctx.fillStyle = MUTED;
        ctx.fillText(String(value), x + barW / 2, y - 7);
      }
    });
  }

  function drawLine(canvas, labels, series, options) {
    const { ctx, w, h } = prep(canvas);
    options = options || {};
    const allValues = series.flatMap(s => s.values);
    const max = Math.max(...allValues, 1);
    const left = 42;
    const right = 16;
    const top = 20;
    const bottom = 36;
    const plotW = w - left - right;
    const plotH = h - top - bottom;
    ctx.strokeStyle = GRID;
    ctx.fillStyle = MUTED;
    ctx.font = "11px Microsoft YaHei";
    ctx.textBaseline = "middle";
    for (let i = 0; i <= 4; i++) {
      const y = top + plotH - (i / 4) * plotH;
      ctx.beginPath();
      ctx.moveTo(left, y);
      ctx.lineTo(w - right, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(String(Math.round((i / 4) * max)), left - 6, y);
    }
    const n = labels.length;
    const step = n > 1 ? plotW / (n - 1) : 0;
    series.forEach((s, si) => {
      const color = COLORS[si % COLORS.length];
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      s.values.forEach((value, i) => {
        const x = left + i * step;
        const y = top + plotH - (value / max) * plotH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.fillStyle = color;
      s.values.forEach((value, i) => {
        const x = left + i * step;
        const y = top + plotH - (value / max) * plotH;
        ctx.beginPath();
        ctx.arc(x, y, 3, 0, Math.PI * 2);
        ctx.fill();
      });
    });
    const showEvery = Math.max(1, Math.ceil(n / 9));
    ctx.fillStyle = "#20303a";
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    labels.forEach((label, i) => {
      if (i % showEvery !== 0 && i !== n - 1) return;
      const x = left + i * step;
      ctx.fillText(truncate(label, 6), x, h - 26);
    });
    if (series.length > 1) {
      ctx.font = "11px Microsoft YaHei";
      series.forEach((s, i) => {
        ctx.fillStyle = COLORS[i % COLORS.length];
        ctx.textAlign = "left";
        ctx.fillText(s.name, left + i * 70, 6);
      });
    }
  }

  function drawGauge(canvas, value, options) {
    const { ctx, w, h } = prep(canvas);
    options = options || {};
    const max = options.max || 1;
    const cx = w / 2;
    const cy = h * 0.82;
    const radius = Math.min(w, h) * 0.38;
    ctx.lineWidth = 12;
    ctx.lineCap = "round";
    ctx.strokeStyle = "#e8eef0";
    ctx.beginPath();
    ctx.arc(cx, cy, radius, Math.PI, Math.PI * 2);
    ctx.stroke();
    const ratio = Math.max(0, Math.min(1, value / max));
    ctx.strokeStyle = COLORS[0];
    ctx.beginPath();
    ctx.arc(cx, cy, radius, Math.PI, Math.PI + ratio * Math.PI);
    ctx.stroke();
    ctx.fillStyle = "#20303a";
    ctx.font = "800 26px Microsoft YaHei";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(Math.round(ratio * 100) + "%", cx, cy - 14);
    ctx.fillStyle = MUTED;
    ctx.font = "12px Microsoft YaHei";
    ctx.fillText(options.label || "置信度", cx, cy + 16);
  }

  window.Charts = {
    COLORS,
    drawPie,
    drawBar,
    drawLine,
    drawGauge,
  };
})();
