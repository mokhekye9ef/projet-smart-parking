// Draws a 16x2 character LCD (HD44780, yellow-green backlight) on a 2D canvas.
// Used both for the 3D module's screen texture and for the HUD replica.
export function drawLCD(ctx, w, h, l1 = '', l2 = '', { on = true } = {}) {
  const bg = on ? '#a6cf3f' : '#5d6b3a';
  ctx.fillStyle = '#0c2a12';
  ctx.fillRect(0, 0, w, h);
  const padX = w * 0.035, padY = h * 0.1;
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, on ? '#b9df52' : '#5d6b3a');
  g.addColorStop(1, bg);
  ctx.fillStyle = g;
  ctx.fillRect(padX * 0.5, padY * 0.5, w - padX, h - padY);
  const cols = 16, rows = 2;
  const cw = (w - padX * 2) / cols, ch = (h - padY * 2) / rows;
  const lines = [l1.padEnd(16).substring(0, 16), l2.padEnd(16).substring(0, 16)];
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `bold ${Math.floor(ch * 0.72)}px "Consolas", "Courier New", monospace`;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = padX + c * cw, y = padY + r * ch;
      ctx.fillStyle = 'rgba(40,70,10,0.10)';               // faint unlit 5x8 cell
      ctx.fillRect(x + cw * 0.07, y + ch * 0.08, cw * 0.86, ch * 0.84);
      const chr = lines[r][c];
      if (chr && chr !== ' ') {
        ctx.fillStyle = '#1b2a06';
        ctx.fillText(chr, x + cw / 2, y + ch / 2 + ch * 0.03);
      }
    }
  }
}
