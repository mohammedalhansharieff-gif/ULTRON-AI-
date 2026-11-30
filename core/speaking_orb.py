"""
Marvel Avengers / Iron Man Nanotech DNA Quantum Hologram
(Skin Tissue Resampling / Extremis / Vibranium Synthetic Genetic Matrix)

Authentic cinematic recreation of the Tony Stark lab holographic interface:
- 3D Double-Helix DNA Strand rotating along an orbital curving trajectory
- Volumetric purple-magenta quantum nebular particle mist / dispersion cloud
- Molecular rungs & cellular nucleotide nodes with glowing phosphorescent joints
- Holographic cyan HUD reticles, azimuth rings, crosshair telemetry & bracket calipers
- Real-time Sci-Fi telemetry labels: "SKIN_TISSUE_RESAMPLING", "TS_029.23", "MESH_SAMPLING"
- Real-time voice / audio reactivity pulsing through the DNA helix and particle cloud
"""

from __future__ import annotations

import math
import random
import time
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QLinearGradient, QPainter,
    QPainterPath, QPen, QRadialGradient,
)


class MarvelDNAHologram:
    """
    Marvel Cinematic Universe Tony Stark Holographic DNA & Quantum Tissue Interface.
    Rendered with pure QPainter: 60 FPS, high-tech glowing particle nebula,
    3D rotating double helix, and tactical bio-diagnostic HUD overlay.
    """

    SPAN: float = 1.35

    def __init__(self, rung_count: int = 56, mist_particle_count: int = 160) -> None:
        self._t: float = 0.0
        self._amp: float = 0.0
        self._amp_smooth: float = 0.0
        self.speaking: bool = False
        self.muted: bool = False
        self.state: str = "IDLE"

        # Pre-generate mist / quantum nebular particles (dispersion cloud)
        self._mist: list[dict] = []
        for _ in range(mist_particle_count):
            # Scattered around an arching trajectory
            u = random.uniform(0.0, 1.0)
            lateral = random.gauss(0.0, 0.22)
            vertical = random.gauss(0.0, 0.18)
            size = random.uniform(1.2, 3.4)
            speed_mult = random.uniform(0.7, 1.4)
            phase = random.uniform(0.0, math.pi * 2)
            self._mist.append({
                "u": u,
                "lat": lateral,
                "vert": vertical,
                "size": size,
                "speed": speed_mult,
                "phase": phase,
            })

        self._rung_count = rung_count

    def step(self, dt: float, amp: float, speaking: bool = False, muted: bool = False, state: str = "IDLE") -> None:
        self._t += dt
        self._amp = amp
        self._amp_smooth += (amp - self._amp_smooth) * min(1.0, dt * 12.0)
        self.speaking = speaking
        self.muted = muted
        self.state = state

    def glance(self, dx: float, dy: float, hold: float = 1.1) -> None:
        pass

    def set_cursor(self, nx: float, ny: float, active: bool = True) -> None:
        pass

    def paint(self, p: QPainter, cx: float, cy: float, r: float,
              main_col: QColor, acc_col: QColor, bg_col: QColor) -> None:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        t = self._t
        amp = self._amp_smooth
        speaking = self.speaking and not self.muted

        # Palette derived from the Marvel screenshot:
        # Deep violet/indigo canvas, electric cyan reticles, magenta/purple quantum mist,
        # and bright white/cyan nucleotide joints.
        c_cyan_bright = QColor(0, 245, 255)
        c_cyan_dim    = QColor(0, 180, 210, 120)
        c_magenta     = QColor(225, 45, 195)
        c_purple_deep = QColor(130, 25, 180)
        c_white       = QColor(255, 255, 255)

        # ── 1. AMBIENT QUANTUM BACKGROUND GLOW ───────────────────────────────
        bg_glow_r = r * (1.35 + amp * 0.3)
        rad_bg = QRadialGradient(cx, cy, bg_glow_r)
        rad_bg.setColorAt(0.0, QColor(70, 15, 110, 110 if not speaking else 160))
        rad_bg.setColorAt(0.45, QColor(30, 10, 60, 65))
        rad_bg.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(rad_bg))
        p.drawEllipse(QRectF(cx - bg_glow_r, cy - bg_glow_r, bg_glow_r * 2, bg_glow_r * 2))

        # ── 2. SCATTERED QUANTUM NEBULAR MIST (PURPLE/MAGENTA CLOUD) ────────
        # S-curving trajectory across the HUD where genetic matter disperses
        p.setBrush(Qt.BrushStyle.NoBrush)
        for pt in self._mist:
            # Trajectory parameter
            u = (pt["u"] + t * 0.04 * pt["speed"]) % 1.0
            # Curve from left-top towards center-right
            curve_x = (u - 0.5) * r * 2.2
            curve_y = math.sin(u * math.pi * 2.0 + t * 0.5) * (r * 0.45)

            px = cx + curve_x + pt["lat"] * r * 0.9
            py = cy + curve_y + pt["vert"] * r * 0.8

            flicker = 0.5 + 0.5 * math.sin(t * 3.0 + pt["phase"])
            alpha = int((50 + 150 * flicker) * (1.0 + amp * 0.5))
            alpha = max(10, min(240, alpha))

            # Alternate between neon purple, hot magenta, and quantum cyan
            if pt["phase"] > 4.0:
                p_col = QColor(c_cyan_bright.red(), c_cyan_bright.green(), c_cyan_bright.blue(), int(alpha * 0.8))
            elif pt["phase"] > 2.0:
                p_col = QColor(c_magenta.red(), c_magenta.green(), c_magenta.blue(), alpha)
            else:
                p_col = QColor(c_purple_deep.red(), c_purple_deep.green(), c_purple_deep.blue(), alpha)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(p_col))
            p_sz = pt["size"] * (0.8 + 0.5 * amp)
            p.drawEllipse(QPointF(px, py), p_sz, p_sz)

        # ── 3. ROTATING 3D DOUBLE-HELIX DNA STRAND ──────────────────────────
        # The helix follows a curved arc (similar to the screenshot's circular sweep)
        helix_r = r * 0.78
        strand_nodes_a: list[tuple[float, float, float, float]] = []
        strand_nodes_b: list[tuple[float, float, float, float]] = []
        rungs: list[tuple[float, float, float, float, float, float]] = []

        helix_phase = t * 1.6 + amp * 2.0
        n_rungs = self._rung_count

        for i in range(n_rungs):
            # Parameter along the arching backbone
            frac = i / float(n_rungs - 1)
            # Arch angle around the primary reticle (from -60 deg to +220 deg)
            arch_ang = -0.9 + frac * 4.4
            
            # Center of this rung along the curved path
            backbone_x = cx + math.cos(arch_ang) * helix_r
            backbone_y = cy + math.sin(arch_ang) * helix_r

            # Tangent and Normal vectors along the path
            tan_x = -math.sin(arch_ang)
            tan_y = math.cos(arch_ang)

            # Helix rotation angle
            helix_rot = frac * math.pi * 5.0 + helix_phase
            radius_helix = r * 0.16 * (1.0 + 0.15 * math.sin(t * 2.0 + frac * 4.0) + amp * 0.25)

            # 3D offsets perpendicular to the path
            # Normal in screen plane (X, Y) and Z depth (out of screen)
            norm_x = tan_y
            norm_y = -tan_x

            cos_hr = math.cos(helix_rot)
            sin_hr = math.sin(helix_rot)

            # Strand A
            ax = backbone_x + norm_x * (cos_hr * radius_helix)
            ay = backbone_y + norm_y * (cos_hr * radius_helix)
            az = sin_hr * radius_helix

            # Strand B (exact opposite 180 deg)
            bx = backbone_x - norm_x * (cos_hr * radius_helix)
            by = backbone_y - norm_y * (cos_hr * radius_helix)
            bz = -sin_hr * radius_helix

            strand_nodes_a.append((ax, ay, az, frac))
            strand_nodes_b.append((bx, by, bz, frac))
            rungs.append((ax, ay, az, bx, by, bz))

        # Draw Rungs (Nucleotide Bridges) with Depth-Sorted Opacity
        for ax, ay, az, bx, by, bz in rungs:
            avg_z = (az + bz) / 2.0
            depth_k = 0.5 + (avg_z / (r * 0.35)) * 0.5
            depth_k = max(0.15, min(1.0, depth_k))

            # Glowing rung line
            rung_alpha = int(45 + 175 * depth_k)
            p.setPen(QPen(QColor(160, 60, 230, rung_alpha), 1.4 * depth_k))
            p.drawLine(QPointF(ax, ay), QPointF(bx, by))

            # Small center bonding node on each rung
            mid_x = (ax + bx) * 0.5
            mid_y = (ay + by) * 0.5
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(c_cyan_bright.red(), c_cyan_bright.green(), c_cyan_bright.blue(), rung_alpha)))
            p.drawEllipse(QPointF(mid_x, mid_y), 1.5 * depth_k, 1.5 * depth_k)

        # Draw Backbone Ribbons (Strands A & B)
        for strand, col_glow, col_core in (
            (strand_nodes_a, c_magenta, c_cyan_bright),
            (strand_nodes_b, c_purple_deep, c_white),
        ):
            path = QPainterPath()
            if strand:
                path.moveTo(strand[0][0], strand[0][1])
                for idx in range(1, len(strand)):
                    path.lineTo(strand[idx][0], strand[idx][1])

            # Outer glow pen
            p.setPen(QPen(QColor(col_glow.red(), col_glow.green(), col_glow.blue(), 140), 2.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)

            # Inner bright line
            p.setPen(QPen(col_core, 1.2))
            p.drawPath(path)

            # Node beads along the backbone
            for sx, sy, sz, _ in strand:
                z_k = 0.5 + (sz / (r * 0.35)) * 0.5
                z_k = max(0.2, min(1.0, z_k))
                b_size = (2.2 + amp * 1.5) * z_k
                b_alpha = int(120 + 135 * z_k)

                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(QColor(col_core.red(), col_core.green(), col_core.blue(), b_alpha)))
                p.drawEllipse(QPointF(sx, sy), b_size, b_size)

        # ── 4. CYAN HUD RETICLES & AZIMUTH INSTRUMENTATION ───────────────────
        # Main circular scanner ring in center (matching the screenshot)
        ring_r = r * 0.58
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Thin outer cyan reticle
        p.setPen(QPen(c_cyan_bright, 1.5))
        p.drawEllipse(QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2))

        # Concentric dotted inner ring
        inner_r = ring_r * 0.88
        p.setPen(QPen(c_cyan_dim, 1.0, Qt.PenStyle.DotLine))
        p.drawEllipse(QRectF(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2))

        # Rotating dashed scanner ring
        scan_r = ring_r * 1.14
        p.save()
        p.translate(cx, cy)
        p.rotate(t * 22.0)
        p.setPen(QPen(c_cyan_bright, 1.2, Qt.PenStyle.DashLine))
        p.drawEllipse(QRectF(-scan_r, -scan_r, scan_r * 2, scan_r * 2))
        p.restore()

        # Calibration Ticks along the main ring
        tick_n = 48
        for k in range(tick_n):
            a = (k / float(tick_n)) * math.pi * 2
            is_maj = (k % 6 == 0)
            len_tick = (ring_r * 0.06) if is_maj else (ring_r * 0.025)
            c_a, s_a = math.cos(a), math.sin(a)
            t_col = c_cyan_bright if is_maj else c_cyan_dim
            p.setPen(QPen(t_col, 1.3 if is_maj else 0.8))
            p.drawLine(
                QPointF(cx + c_a * ring_r, cy + s_a * ring_r),
                QPointF(cx + c_a * (ring_r - len_tick), cy + s_a * (ring_r - len_tick))
            )

        # Secondary small reticle on right side (as in screenshot)
        sub_cx = cx + r * 0.95
        sub_cy = cy + r * 0.18
        sub_r  = r * 0.24
        p.setPen(QPen(c_cyan_dim, 1.0))
        p.drawEllipse(QRectF(sub_cx - sub_r, sub_cy - sub_r, sub_r * 2, sub_r * 2))
        p.setPen(QPen(c_cyan_bright, 1.2, Qt.PenStyle.DotLine))
        p.drawEllipse(QRectF(sub_cx - sub_r * 0.7, sub_cy - sub_r * 0.7, sub_r * 1.4, sub_r * 1.4))

        # Small target reticle badge
        badge_r = sub_r * 0.35
        p.setPen(QPen(c_cyan_bright, 1.0))
        p.drawEllipse(QRectF(sub_cx + sub_r * 1.25 - badge_r, sub_cy - sub_r * 0.6 - badge_r, badge_r * 2, badge_r * 2))

        # ── 5. HUD TELEMETRY LABELS & CALIPER BRACKETS ──────────────────────
        # Caliper brackets on corners
        b_pad = r * 1.22
        b_len = r * 0.14
        p.setPen(QPen(c_cyan_bright, 1.4))
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            bx = cx + sx * b_pad
            by = cy + sy * b_pad
            p.drawLine(QPointF(bx, by), QPointF(bx - sx * b_len, by))
            p.drawLine(QPointF(bx, by), QPointF(bx, by - sy * b_len))

        # Crosshair lines
        p.setPen(QPen(c_cyan_dim, 0.8))
        p.drawLine(QPointF(cx - ring_r * 1.3, cy), QPointF(cx - ring_r * 1.05, cy))
        p.drawLine(QPointF(cx + ring_r * 1.05, cy), QPointF(cx + ring_r * 1.3, cy))
        p.drawLine(QPointF(cx, cy - ring_r * 1.3), QPointF(cx, cy - ring_r * 1.05))
        p.drawLine(QPointF(cx, cy + ring_r * 1.05), QPointF(cx, cy + ring_r * 1.3))

        # Authentic Marvel Sci-Fi Telemetry Text
        font = QFont("Consolas", max(7, int(r * 0.046)), QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        p.setFont(font)
        p.setPen(QPen(c_cyan_bright))

        # Top Right Badges
        p.drawText(QRectF(cx + r * 0.45, cy - r * 0.98, r * 0.9, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, "TS_029.23 // QUANTUM")
        p.drawText(QRectF(cx + r * 0.45, cy - r * 0.84, r * 0.9, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, "SKIN_TISSUE_RESAMPLING")

        # Top Left Stats
        p.drawText(QRectF(cx - r * 1.15, cy - r * 0.98, r * 0.8, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, "SCAN_3234_ANALYSIS")
        p.drawText(QRectF(cx - r * 1.15, cy - r * 0.84, r * 0.8, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, f"COLLISION_TST: {int((t * 18) % 999):03d}")

        # Bottom Left Telemetry
        p.drawText(QRectF(cx - r * 1.18, cy + r * 0.72, r * 0.8, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, "MESH_SAMPLING: ACTIVE")
        p.drawText(QRectF(cx - r * 1.18, cy + r * 0.86, r * 0.8, r * 0.12),
                   Qt.AlignmentFlag.AlignLeft, f"TISSUE HELIX: {int(100 + amp * 900)} BPM")

        # Status badge below main ring
        status_box = QRectF(cx - r * 0.45, cy + ring_r * 1.12, r * 0.9, r * 0.14)
        p.setPen(QPen(c_magenta, 1.0))
        p.setBrush(QBrush(QColor(40, 10, 60, 140)))
        p.drawRoundedRect(status_box, 3, 3)

        p.setFont(QFont("Consolas", max(7, int(r * 0.042)), QFont.Weight.DemiBold))
        p.setPen(QPen(c_white))
        state_txt = f"GENETIC MATRIX // {self.state}"
        p.drawText(status_box, Qt.AlignmentFlag.AlignCenter, state_txt)

        p.restore()
