"""Native PyQt6 OpenGL 12,000-particle Speaking Orb HUD (1:1 port of speaking-orb.tsx)."""

from __future__ import annotations

import math
import time

import numpy as np
from PyQt6.QtCore import QLineF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QSurfaceFormat
from PyQt6.QtOpenGL import (
    QOpenGLBuffer,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLVersionFunctionsFactory,
    QOpenGLVersionProfile,
    QOpenGLVertexArrayObject,
)
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtWidgets import QSizePolicy, QWidget

_GL_FLOAT = 0x1406
_GL_TRIANGLES = 0x0004
_GL_COLOR_BUFFER_BIT = 0x00004000
_GL_BLEND = 0x0BE2
_GL_ONE = 1
_GL_ZERO = 0
_GL_DEPTH_TEST = 0x0B71
_GL_CULL_FACE = 0x0B44

_STATES = ("listening", "thinking", "searching", "speaking", "done")
_COLORS = (
    (255.0, 185.0, 105.0),  # listening: warm amber
    (178.0, 151.0, 255.0),  # thinking: violet neural knot
    (97.0, 219.0, 249.0),   # searching: cyan orbital bands
    (255.0, 150.0, 214.0),  # speaking: luminous magenta/pink
    (136.0, 239.0, 194.0),  # done: emerald mint
)
_SEARCHING_TASKS = {
    "web_search", "youtube_video", "identify_song", "browser_control",
    "web_autopilot", "flight_finder", "network_scanner", "network_auditor",
    "cloud_watchtower", "airspace_sentinel", "weather_report",
}

_HALO_VERT = """
layout(location=0) in vec2 a_pos;
void main() {
    gl_Position = vec4(a_pos, 0.0, 1.0);
}
"""

_HALO_FRAG = """
out vec4 fragColor;
uniform vec2  uResolution;
uniform vec3  uColor;
uniform float uEnv;
uniform float uSpkW;

void main() {
    float sq = min(uResolution.x, uResolution.y);
    float unit = max(0.001, sq / 720.0);
    vec2 center = uResolution * 0.5;
    float dist = length(gl_FragCoord.xy - center) / unit;
    float maxR = 305.0 + 25.0 * uEnv * uSpkW;
    float glow = 0.075 + 0.05 * uEnv * uSpkW;
    float t = clamp(dist / maxR, 0.0, 1.0);
    float a = (t < 0.57)
        ? mix(glow, glow * 0.47, t / 0.57)
        : mix(glow * 0.47, 0.0, (t - 0.57) / 0.43);
    vec3 bg = vec3(0.02745, 0.02745, 0.04706); // #07070c
    fragColor = vec4(mix(bg, uColor, clamp(a, 0.0, 1.0)), 1.0);
}
"""

_ORB_VERT = """
layout(location=0) in vec3 a_pos3;   // (x, y, z) on unit sphere
layout(location=1) in vec4 a_meta;   // (a, u, sa, ca)
layout(location=2) in vec3 a_quad;   // (corner_x, corner_y, particle_index)

uniform vec2  uResolution;
uniform float uTime;
uniform float uLevel;
uniform float uEnv;
uniform vec4  uWeightsA;
uniform float uWeight4;
uniform vec4  uOnsetsA;
uniform vec4  uOnsetsB;
uniform int   uOnsetCount;
uniform float uCount;
uniform float uRing;
uniform float uFine;
uniform float uLight;

out vec2  v_uv;
out float v_alpha;
out float v_spark;

const float TAU = 6.283185307179586;

void main() {
    float px  = a_pos3.x;
    float py  = a_pos3.y;
    float pz  = a_pos3.z;
    float pa  = a_meta.x;
    float pu  = a_meta.y;
    float psa = a_meta.z;
    float pca = a_meta.w;
    int   idx = int(a_quad.z + 0.5);

    float w0 = uWeightsA.x;
    float w1 = uWeightsA.y;
    float w2 = uWeightsA.z;
    float w3 = uWeightsA.w;
    float w4 = uWeight4;

    float spin = uTime * 0.23;
    float cs = cos(spin);
    float sn = sin(spin);
    float wave = 8.0 + uLevel * 22.0;

    float vx = 0.0;
    float vy = 0.0;
    float vz = 0.0;
    float lit = 0.0;

    if (w0 > 0.001) {
        float x0 = px * cs + pz * sn;
        float z0 = pz * cs - px * sn;
        float r0 = (192.0 + sin(py * 11.0 - uTime * 3.0 + pa * 0.03) * wave + sin(pa * 0.17 + uTime * 2.0) * 5.0) * w0;
        vx += x0 * r0;
        vy += py * r0;
        vz += z0 * r0;
    }

    if (w1 > 0.001) {
        float theta = pu * TAU * 3.0 + uTime * 0.57;
        float phi   = pu * TAU * 8.0 - uTime * 0.48;
        float rt    = 137.0 + 41.0 * cos(phi) + 24.0 * psa;
        float bx    = rt * cos(theta);
        float bz    = rt * sin(theta);
        float by    = 65.0 * sin(phi) + 17.0 * py;
        vx += bx * w1;
        vy += (by * 0.77 - bz * 0.52) * w1;
        vz += (by * 0.52 + bz * 0.77) * w1;
    }

    if (w2 > 0.001) {
        int band = idx - (idx / 3) * 3;
        float tilt = (band == 0) ? 0.32 : ((band == 1) ? -0.72 : 1.08);
        float rot  = (band == 0) ? 0.0  : ((band == 1) ?  1.02 : -0.82);
        float ct = cos(tilt + 1.0);
        float st = sin(tilt + 1.0);
        float cr = cos(rot);
        float sr = sin(rot);
        float angle  = pu * TAU * 5.0 + uTime * (0.7 + float(band) * 0.2);
        float radius = 196.0 + 11.0 * psa;
        float sx = cos(angle) * radius;
        float sy = sin(angle) * radius;
        float sy2 = sy * ct;
        float sz  = sy * st;
        vx += (sx * cr - sy2 * sr) * w2;
        vy += (sx * sr + sy2 * cr) * w2;
        vz += sz * w2;
    }

    if (w3 > 0.001) {
        float x3 = px * cs + pz * sn;
        float z3 = pz * cs - px * sn;
        float lobe = sin(x3 * 2.3 + uTime * 1.4) * sin(py * 2.9 - uTime * 1.1) * cos(z3 * 2.1 + uTime * 0.8);
        float r3 = 184.0 + 16.0 * uEnv + lobe * (5.0 + 19.0 * uEnv) + sin(py * 7.0 - uTime * 2.2) * 3.0 * uEnv;
        for (int j = 0; j < 8; j++) {
            if (j >= uOnsetCount) break;
            float ot = (j == 0) ? uOnsetsA.x : ((j == 1) ? uOnsetsA.y : ((j == 2) ? uOnsetsA.z : ((j == 3) ? uOnsetsA.w :
                       ((j == 4) ? uOnsetsB.x : ((j == 5) ? uOnsetsB.y : ((j == 6) ? uOnsetsB.z : uOnsetsB.w))))));
            float age = uTime - ot;
            if (age >= 0.0 && age < 1.2) {
                float rh = -1.15 + age * 2.1;
                float rg = pow(1.0 - age / 1.2, 2.0);
                float d  = (py - rh) / 0.15;
                float g  = exp(-d * d) * rg;
                r3  += 7.0 * g;
                lit += g;
            }
        }
        vx += x3 * r3 * w3;
        vy += py * r3 * w3;
        vz += z3 * r3 * w3;
        lit *= w3;
    }

    if (w4 > 0.001) {
        float fi = float(idx);
        if (fi < uRing) {
            float q  = (fi / uRing) * TAU;
            float rr = 173.0 + 9.0 * psa;
            vx += cos(q) * rr * w4;
            vy += sin(q) * rr * w4;
            vz += 8.0 * psa * w4;
        } else {
            float q = (fi - uRing) / max(1.0, uCount - uRing);
            bool first = q < 0.38;
            float v = first ? (q / 0.38) : ((q - 0.38) / 0.62);
            vx += ((first ? (-81.0 + 58.0 * v) : (-23.0 + 116.0 * v)) + 6.0 * psa) * w4;
            vy += ((first ? (57.0 * v) : (57.0 - 133.0 * v)) + 6.0 * pca) * w4;
        }
    }

    float sq   = min(uResolution.x, uResolution.y);
    float unit = sq / 720.0;

    float depth = (vz + 240.0) / 480.0;
    float persp = 850.0 / (850.0 - vz);
    float alpha = 0.22 + 0.72 * depth + 0.35 * uEnv * w3;
    float pr    = (0.8 + depth * 1.35) * (0.75 + 0.25 * sin(pa + uTime * 1.6)) * uFine * (1.0 + 0.5 * min(1.0, lit));

    float d_size  = pr * 9.0 * unit;
    float clamped = max(d_size, 2.0);
    float k       = min(1.0, (d_size * d_size) / (clamped * clamped));

    v_alpha = min(1.0, (alpha + 1.2 * lit) * uLight) * k;
    v_spark = (vz > 75.0 || lit > 0.25)
        ? ((max(alpha - 0.5, 0.0) + lit * 0.8) * 0.75 * uLight * k)
        : 0.0;

    // Flip vy so +Y points downward (matching HTML5 2D/WebGL coordinate system)
    vec2 centerPx = uResolution * 0.5 + vec2(vx * persp * unit, -vy * persp * unit);
    vec2 vertPx   = centerPx + a_quad.xy * (clamped * 0.5);
    gl_Position   = vec4((vertPx / uResolution) * 2.0 - 1.0, 0.0, 1.0);
    v_uv          = a_quad.xy;
}
"""

_ORB_FRAG = """
in vec2  v_uv;
in float v_alpha;
in float v_spark;

uniform vec3 uColor;
out vec4 fragColor;

void main() {
    float r = length(v_uv);
    if (r > 1.0) discard;
    float dotv = mix(1.0, 0.065, smoothstep(0.17, 0.23, r)) * (1.0 - smoothstep(0.9, 1.0, r));
    float sp   = mix(1.0, 0.065, smoothstep(0.08, 0.12, r)) * (1.0 - smoothstep(0.17, 0.2, r));
    fragColor = vec4(
        uColor * dotv * v_alpha + vec3(sp * v_spark),
        min(1.0, dotv * v_alpha + sp * v_spark)
    );
}
"""


def _build_particle_vertices(count: int = 12000) -> bytes:
    """Pre-compute Fibonacci sphere particle seeds expanded into quad vertices (10 floats/vert)."""
    idx = np.arange(count, dtype=np.float64)
    jitter = ((1.0 - 1000.0 / count) * 1.6) / math.sqrt(count) if count > 1000 else 0.0

    def _rnd(n: np.ndarray) -> np.ndarray:
        x = np.sin(n * 12.9898) * 43758.5453
        return x - np.floor(x)

    y0 = 1.0 - (2.0 * (idx + 0.5)) / count
    a = idx * 2.399963229728653 + (_rnd(idx) - 0.5) * jitter * 6.0
    y = np.clip(y0 + (_rnd(idx + 0.37) - 0.5) * jitter, -1.0, 1.0)
    r_xy = np.sqrt(np.maximum(0.0, 1.0 - y * y))

    px = np.cos(a) * r_xy
    py = y
    pz = np.sin(a) * r_xy
    pu = idx / count
    sa = np.sin(a)
    ca = np.cos(a)

    per_particle = np.stack([px, py, pz, a, pu, sa, ca], axis=1).astype(np.float32)  # (N, 7)
    # Expand each particle into 6 quad vertices -> (N, 6, 10)
    corners = np.array(
        [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]],
        dtype=np.float32,
    )
    verts = np.empty((count, 6, 10), dtype=np.float32)
    verts[:, :, :7] = per_particle[:, None, :]
    verts[:, :, 7:9] = corners[None, :, :]
    verts[:, :, 9] = idx.astype(np.float32)[:, None]
    return verts.reshape(-1).tobytes()


class SpeakingOrbGLWidget(QOpenGLWidget):
    """Hardware-accelerated 12,000-particle Speaking Orb with smooth state morphing."""

    def __init__(self, count: int = 12000, parent=None) -> None:
        super().__init__(parent)
        self._count = count
        self._ring = float(round(count * 0.65))
        self._fine = max(0.5, (1000.0 / count) ** 0.55)
        self._light = min(1.0, (1000.0 / (count * self._fine * self._fine)) ** 0.35)

        self._gl = None
        self._halo_prog: QOpenGLShaderProgram | None = None
        self._halo_vao: QOpenGLVertexArrayObject | None = None
        self._halo_vbo: QOpenGLBuffer | None = None

        self._orb_prog: QOpenGLShaderProgram | None = None
        self._orb_vao: QOpenGLVertexArrayObject | None = None
        self._orb_vbo: QOpenGLBuffer | None = None
        self._gl_ready = False
        self._gl_error = ""

        # Animation & voice state
        self._time = 0.0
        self._weights = [1.0, 0.0, 0.0, 0.0, 0.0]  # start in "listening"
        self._target_state = "listening"
        self._level = 0.25
        self._env = 0.0
        self._onsets: list[float] = []
        self._muted = False
        self._done_until = 0.0
        self._was_busy = False

    def trigger_done(self, hold_seconds: float = 1.0) -> None:
        self._done_until = time.monotonic() + hold_seconds

    def current_rgb(self) -> tuple[int, int, int]:
        if self._muted:
            return (130, 140, 155)
        r = sum(_COLORS[i][0] * self._weights[i] for i in range(5))
        g = sum(_COLORS[i][1] * self._weights[i] for i in range(5))
        b = sum(_COLORS[i][2] * self._weights[i] for i in range(5))
        return (
            max(0, min(255, int(round(r)))),
            max(0, min(255, int(round(g)))),
            max(0, min(255, int(round(b)))),
        )

    def step(
        self,
        dt: float,
        amp: float = 0.0,
        speaking: bool = False,
        muted: bool = False,
        state: str = "ONLINE",
        active_task: str = "",
    ) -> None:
        dt = max(0.0, min(0.05, float(dt)))
        self._time += dt
        self._muted = bool(muted)
        amp = max(0.0, min(1.0, float(amp)))
        now = time.monotonic()

        # Map Ultron runtime state into realistic SpeakingOrb geometry states
        st = (state or "ONLINE").upper()
        task_l = (active_task or "").lower().strip()
        if self._muted:
            self._target_state = "listening"
            target_level = 0.06
        elif speaking:
            self._target_state = "speaking"
            self._was_busy = True
            target_level = 0.25 + amp * 0.75
        elif task_l and (task_l in _SEARCHING_TASKS or "search" in task_l):
            self._target_state = "searching"
            self._was_busy = True
            target_level = 0.45
        elif st == "PROCESSING":
            self._target_state = "searching"
            self._was_busy = True
            target_level = 0.45
        elif st == "THINKING" or task_l:
            self._target_state = "thinking"
            self._was_busy = True
            target_level = 0.35
        elif now < self._done_until:
            self._target_state = "done"
            target_level = 0.25
        else:
            if self._was_busy and st in ("ONLINE", "READY"):
                self._was_busy = False
                self._done_until = now + 0.85
                self._target_state = "done"
            else:
                self._target_state = "listening"
            target_level = 0.22 + amp * 1.15

        self._level += (min(1.0, target_level) - self._level) * 0.35

        # Exponential state morph blending (exact k = 1 - exp(-dt * 7))
        k = 1.0 - math.exp(-dt * 7.0)
        for i, name in enumerate(_STATES):
            goal = 1.0 if name == self._target_state else 0.0
            self._weights[i] += (goal - self._weights[i]) * k

        # Audio speech envelope + syllable onset shockwave rings
        raw_env = min(1.0, amp * 1.35) if speaking else 0.0
        prev_env = self._env
        self._env += (raw_env - self._env) * (0.55 if raw_env > self._env else 0.18)
        if speaking and (self._env - prev_env) > 0.055:
            last_onset = self._onsets[-1] if self._onsets else -10.0
            if (self._time - last_onset) > 0.12:
                self._onsets.append(self._time)
        self._onsets = [o for o in self._onsets if (self._time - o) < 1.2][-8:]

    def _resolve_gl_functions(self):
        ctx = self.context()
        if ctx is None:
            return None
        for major, minor, core in ((4, 1, True), (2, 1, False), (2, 0, False)):
            prof = QOpenGLVersionProfile()
            prof.setVersion(major, minor)
            if core:
                prof.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
            funcs = QOpenGLVersionFunctionsFactory.get(prof, ctx)
            if funcs is not None:
                return funcs
        return None

    def _cleanup_gl(self) -> None:
        self._gl_ready = False
        for attr in ("_halo_vbo", "_halo_vao", "_orb_vbo", "_orb_vao"):
            obj = getattr(self, attr, None)
            if obj is not None:
                try:
                    obj.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)
        for attr in ("_halo_prog", "_orb_prog"):
            prog = getattr(self, attr, None)
            if prog is not None:
                try:
                    prog.removeAllShaders()
                except Exception:
                    pass
                setattr(self, attr, None)

    def initializeGL(self) -> None:
        self._cleanup_gl()
        ctx = self.context()
        if ctx is None:
            self._gl_error = "OpenGL context unavailable"
            return
        self._gl = self._resolve_gl_functions()
        if self._gl is None:
            self._gl_error = "OpenGL functions unavailable"
            return

        header = "#version 300 es\nprecision highp float;\n" if ctx.isOpenGLES() else "#version 330 core\n"

        # 1. Halo shader + fullscreen triangle
        hp = QOpenGLShaderProgram(self)
        if (
            not hp.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, header + _HALO_VERT)
            or not hp.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, header + _HALO_FRAG)
            or not hp.link()
        ):
            self._gl_error = f"Halo shader error: {hp.log()}"
            print(f"[SpeakingOrb] {self._gl_error}")
            return

        h_vao = QOpenGLVertexArrayObject(self)
        h_vao.create()
        h_vao.bind()
        h_vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        h_vbo.create()
        h_vbo.bind()
        tri = np.array([-1.0, -1.0, 3.0, -1.0, -1.0, 3.0], dtype=np.float32).tobytes()
        h_vbo.allocate(tri, len(tri))
        hp.bind()
        hp.enableAttributeArray(0)
        hp.setAttributeBuffer(0, _GL_FLOAT, 0, 2, 0)
        hp.release()
        h_vbo.release()
        h_vao.release()

        # 2. 12,000-particle Speaking Orb shader + static quad VBO
        op = QOpenGLShaderProgram(self)
        if (
            not op.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, header + _ORB_VERT)
            or not op.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, header + _ORB_FRAG)
            or not op.link()
        ):
            self._gl_error = f"Orb shader error: {op.log()}"
            print(f"[SpeakingOrb] {self._gl_error}")
            return

        o_vao = QOpenGLVertexArrayObject(self)
        o_vao.create()
        o_vao.bind()
        o_vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        o_vbo.create()
        o_vbo.bind()
        vbytes = _build_particle_vertices(self._count)
        o_vbo.allocate(vbytes, len(vbytes))
        stride = 10 * 4
        op.bind()
        op.enableAttributeArray(0)
        op.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)
        op.enableAttributeArray(1)
        op.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 4, stride)
        op.enableAttributeArray(2)
        op.setAttributeBuffer(2, _GL_FLOAT, 7 * 4, 3, stride)
        op.release()
        o_vbo.release()
        o_vao.release()

        self._halo_prog, self._halo_vao, self._halo_vbo = hp, h_vao, h_vbo
        self._orb_prog, self._orb_vao, self._orb_vbo = op, o_vao, o_vbo
        self._gl_ready = True
        self._gl_error = ""

        try:
            ctx.aboutToBeDestroyed.connect(self._cleanup_gl)
        except Exception:
            pass

    def resizeGL(self, w: int, h: int) -> None:
        if not self._gl_ready or self._gl is None:
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        self._gl.glViewport(0, 0, max(1, int(w * dpr)), max(1, int(h * dpr)))

    def paintGL(self) -> None:
        if not self._gl_ready or self._gl is None:
            return

        dpr = max(1.0, float(self.devicePixelRatioF()))
        px_w = max(1, int(self.width() * dpr))
        px_h = max(1, int(self.height() * dpr))

        r_i, g_i, b_i = self.current_rgb()
        r_f, g_f, b_f = r_i / 255.0, g_i / 255.0, b_i / 255.0
        if self._muted:
            r_f, g_f, b_f = r_f * 0.45, g_f * 0.45, b_f * 0.45

        self._gl.glViewport(0, 0, px_w, px_h)
        self._gl.glDisable(_GL_DEPTH_TEST)
        self._gl.glDisable(_GL_CULL_FACE)
        self._gl.glClearColor(0.02745, 0.02745, 0.04706, 1.0)
        self._gl.glClear(_GL_COLOR_BUFFER_BIT)

        # Pass 1: Radial halo aura
        self._gl.glDisable(_GL_BLEND)
        self._halo_prog.bind()
        self._halo_prog.setUniformValue("uResolution", float(px_w), float(px_h))
        self._halo_prog.setUniformValue("uColor", float(r_f), float(g_f), float(b_f))
        self._halo_prog.setUniformValue("uEnv", float(self._env))
        self._halo_prog.setUniformValue("uSpkW", float(self._weights[3]))
        self._halo_vao.bind()
        self._gl.glDrawArrays(_GL_TRIANGLES, 0, 3)
        self._halo_vao.release()
        self._halo_prog.release()

        # Pass 2: 12,000 additive particles
        self._gl.glEnable(_GL_BLEND)
        self._gl.glBlendFunc(_GL_ONE, _GL_ONE)
        self._orb_prog.bind()
        self._orb_prog.setUniformValue("uResolution", float(px_w), float(px_h))
        self._orb_prog.setUniformValue("uTime", float(self._time))
        self._orb_prog.setUniformValue("uLevel", float(self._level))
        self._orb_prog.setUniformValue("uEnv", float(self._env))
        self._orb_prog.setUniformValue(
            "uWeightsA",
            float(self._weights[0]),
            float(self._weights[1]),
            float(self._weights[2]),
            float(self._weights[3]),
        )
        self._orb_prog.setUniformValue("uWeight4", float(self._weights[4]))

        onsets = list(self._onsets) + [0.0] * max(0, 8 - len(self._onsets))
        self._orb_prog.setUniformValue(
            "uOnsetsA", float(onsets[0]), float(onsets[1]), float(onsets[2]), float(onsets[3])
        )
        self._orb_prog.setUniformValue(
            "uOnsetsB", float(onsets[4]), float(onsets[5]), float(onsets[6]), float(onsets[7])
        )
        self._orb_prog.setUniformValue("uOnsetCount", int(min(8, len(self._onsets))))
        self._orb_prog.setUniformValue("uCount", float(self._count))
        self._orb_prog.setUniformValue("uRing", float(self._ring))
        self._orb_prog.setUniformValue("uFine", float(self._fine))
        self._orb_prog.setUniformValue("uLight", float(self._light))
        self._orb_prog.setUniformValue("uColor", float(r_f), float(g_f), float(b_f))

        self._orb_vao.bind()
        self._gl.glDrawArrays(_GL_TRIANGLES, 0, self._count * 6)
        self._orb_vao.release()
        self._orb_prog.release()

        self._gl.glBlendFunc(_GL_ONE, _GL_ZERO)


class OrbStatusBar(QWidget):
    """Minimal obsidian status badge + color-matched waveform beneath the Speaking Orb."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._label = "●  LISTENING"
        self._color = QColor(255, 185, 105)
        self._amp = 0.0
        self._tick = 0
        self._muted = False

    def update_state(
        self,
        label: str,
        rgb: tuple[int, int, int],
        amp: float,
        tick: int,
        muted: bool = False,
    ) -> None:
        self._label = label
        self._color = QColor(*rgb)
        self._amp = float(amp)
        self._tick = int(tick)
        self._muted = bool(muted)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(7, 7, 12))

        W = self.width()
        cx = W / 2.0
        col = QColor(120, 128, 142) if self._muted else self._color

        # Clean pill badge
        box_w = min(310.0, W * 0.72)
        box = QRectF(cx - box_w / 2.0, 2.0, box_w, 24.0)
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 110), 1.0))
        p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 22)))
        p.drawRoundedRect(box, 12.0, 12.0)

        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.setPen(QPen(col, 1))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, self._label)

        # Live waveform reacting to mic / Ultron voice
        wy = 34.0
        N, bw = 36, 8
        wx0 = (W - N * bw) / 2.0
        mid = (N - 1) / 2.0
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(N):
            if self._muted:
                hgt = 2
                cl = QColor(70, 76, 88)
            else:
                env = (1.0 - abs(i - mid) / mid) ** 0.7
                shimmer = 0.55 + 0.45 * math.sin(self._tick * 0.18 + i * 0.7)
                idle = 3.0 + 2.0 * math.sin(self._tick * 0.09 + i * 0.6)
                hgt = int(max(2, min(22, idle + self._amp * 20.0 * env * shimmer)))
                alpha = 230 if hgt > 10 else 120
                cl = QColor(col.red(), col.green(), col.blue(), alpha)
            p.setBrush(QBrush(cl))
            p.drawRoundedRect(QRectF(wx0 + i * bw, wy + 22 - hgt, bw - 2, hgt), 1.5, 1.5)

        p.end()
