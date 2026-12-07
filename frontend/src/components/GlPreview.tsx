import { useEffect, useRef, useState } from 'react'
import type { GeneratorParams, Operation } from '../lib/api'
import { PREVIEW_UNSUPPORTED } from '../lib/preview'

/*
 * Preview em tempo real (WebGL2). Segue o mesmo JSON de parâmetros da versão canônica, mas é
 * APROXIMADO: o gerador aleatório é outro (hash no shader) e as faixas têm altura fixa.
 * pixel_sort e as operações de erro real (databend, png_bend, raw_misread) só existem na versão canônica (Python).
 * Convenção: px = (coluna, linha), linha 0 no topo, como no NumPy.
 */

const VERT = `#version 300 es
in vec2 a_pos;
void main() { gl_Position = vec4(a_pos, 0.0, 1.0); }`

const FRAG = `#version 300 es
precision highp float;
uniform sampler2D u_tex;
uniform vec2 u_res;
uniform int u_op;
uniform int u_flip;
uniform float u_seed;
uniform vec4 u_a;
uniform vec4 u_b;
uniform vec3 u_pal[16];
uniform int u_npal;
out vec4 outColor;

const vec3 V[8] = vec3[8](vec3(0,0,0), vec3(1,0,0), vec3(0,1,0), vec3(0,0,1),
                          vec3(0,1,1), vec3(1,0,1), vec3(1,1,0), vec3(1,1,1));

float hs(float a, float b) {
  vec3 p = fract(vec3(a, b, u_seed) * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yzx + 33.33);
  return fract((p.x + p.y) * p.z);
}
vec3 tex(vec2 px) { return texture(u_tex, (mod(px, u_res) + 0.5) / u_res).rgb; }
vec3 vtx(float i) { return V[int(clamp(i, 0.0, 7.0))]; }

void main() {
  vec2 frag = floor(gl_FragCoord.xy);
  vec2 px = u_flip == 1 ? vec2(frag.x, u_res.y - 1.0 - frag.y) : frag;
  vec3 c = tex(px);
  if (u_op == 1) {            // channel_shift: a=(r_dx,r_dy,g_dx,g_dy) b=(b_dx,b_dy)
    c = vec3(tex(px - u_a.xy).r, tex(px - u_a.zw).g, tex(px - u_b.xy).b);
  } else if (u_op == 2) {     // scanlines: a=(horizontal, density, max_shift, max_height)
    bool hz = u_a.x > 0.5;
    vec2 q = hz ? px : px.yx;
    float W = hz ? u_res.x : u_res.y;
    float band = floor(q.y / max(1.0, floor(u_a.w * 0.5 + 0.5)));
    if (hs(band, 1.0) < u_a.y) {
      q.x -= floor((hs(band, 2.0) < 0.5 ? -1.0 : 1.0) * hs(band, 3.0) * u_a.z * W);
    }
    c = tex(hz ? q : q.yx);
  } else if (u_op == 3) {     // block_shift: a=(block, amount, max_offset, color_fraction)
    vec2 cell = floor(px / u_a.x);
    if (hs(cell.x * 7.0 + cell.y * 131.0, 4.0) < u_a.y) {
      if (hs(cell.x, cell.y + 11.0) < u_a.w) {
        c = vtx(floor(hs(cell.y, cell.x + 5.0) * 8.0));
      } else {
        float off = floor((hs(cell.y, cell.x + 3.0) < 0.5 ? -1.0 : 1.0) * hs(cell.x + 9.0, cell.y) * u_a.z * u_res.x);
        c = tex(vec2(clamp(px.x + off, 0.0, u_res.x - 1.0), px.y));
      }
    }
  } else if (u_op == 4) {     // quantize: a.x = mix
    float best = 1e9; vec3 q = c;
    for (int i = 0; i < 16; i++) {
      if (i >= u_npal) break;
      vec3 d = c - u_pal[i]; float e = dot(d, d);
      if (e < best) { best = e; q = u_pal[i]; }
    }
    c = mix(c, q, u_a.x);
  } else if (u_op == 5) {     // noise: a=(gaussian, amount, monochrome)
    if (u_a.x > 0.5) {
      float r = sqrt(-2.0 * log(max(hs(px.x, px.y), 1e-6)));
      float t = 6.28318 * hs(px.y + 0.5, px.x + 0.25);
      vec3 n = u_a.z > 0.5 ? vec3(r * cos(t))
        : vec3(r * cos(t), r * sin(t), sqrt(-2.0 * log(max(hs(px.x + 0.7, px.y + 0.3), 1e-6))) * cos(6.28318 * hs(px.x + 0.1, px.y + 0.9)));
      c = clamp(c + n * u_a.y * 0.5, 0.0, 1.0);
    } else if (hs(px.x, px.y) < u_a.y * 0.5) {
      c = u_a.z > 0.5 ? vec3(step(0.5, hs(px.y, px.x))) : vtx(floor(hs(px.x + 3.0, px.y) * 8.0));
    }
  }
  outColor = vec4(c, 1.0);
}`

const OP_CODE: Record<string, number> = { channel_shift: 1, scanlines: 2, block_shift: 3, quantize: 4, noise: 5 }

const VERTEX_PAL = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1]

const n = (v: unknown) => Number(v ?? 0)
function hexToRgb(h: string): number[] {
  const s = h.replace('#', '')
  return [0, 2, 4].map((i) => parseInt(s.slice(i, i + 2), 16) / 255)
}

function uniformsFor(op: Operation): { a: number[]; b: number[]; pal?: number[] } {
  switch (op.op) {
    case 'channel_shift':
      return { a: [n(op.r_dx), n(op.r_dy), n(op.g_dx), n(op.g_dy)], b: [n(op.b_dx), n(op.b_dy), 0, 0] }
    case 'scanlines':
      return { a: [op.orientation === 'horizontal' ? 1 : 0, n(op.density), n(op.max_shift), n(op.max_height)], b: [0, 0, 0, 0] }
    case 'block_shift':
      return { a: [n(op.block_size), n(op.amount), n(op.max_offset), n(op.color_fraction)], b: [0, 0, 0, 0] }
    case 'quantize': {
      const colors = op.palette === 'custom' && Array.isArray(op.colors) && op.colors.length ? (op.colors as string[]).slice(0, 16).flatMap(hexToRgb) : VERTEX_PAL
      return { a: [n(op.mix), 0, 0, 0], b: [0, 0, 0, 0], pal: colors }
    }
    case 'noise':
      return { a: [op.mode === 'gaussian' ? 1 : 0, n(op.amount), op.monochrome ? 1 : 0, 0], b: [0, 0, 0, 0] }
  }
  return { a: [0, 0, 0, 0], b: [0, 0, 0, 0] }
}

function compile(gl: WebGL2RenderingContext): WebGLProgram {
  const sh = (type: number, src: string) => {
    const s = gl.createShader(type)!
    gl.shaderSource(s, src)
    gl.compileShader(s)
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? 'shader')
    return s
  }
  const p = gl.createProgram()!
  gl.attachShader(p, sh(gl.VERTEX_SHADER, VERT))
  gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FRAG))
  gl.linkProgram(p)
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) ?? 'link')
  return p
}

function makeTex(gl: WebGL2RenderingContext, w: number, h: number, src?: TexImageSource): WebGLTexture {
  const t = gl.createTexture()!
  gl.bindTexture(gl.TEXTURE_2D, t)
  if (src) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src)
  else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
    gl.texParameteri(gl.TEXTURE_2D, k, v)
  return t
}

interface GlState {
  gl: WebGL2RenderingContext
  prog: WebGLProgram
  src: WebGLTexture
  ping: [WebGLTexture, WebGLTexture]
  fbo: [WebGLFramebuffer, WebGLFramebuffer]
  w: number
  h: number
}

export default function GlPreview({ src, params }: { src: string; params: GeneratorParams }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const stateRef = useRef<GlState | null>(null)
  const [ready, setReady] = useState(0)
  const [error, setError] = useState<string | null>(null)

  // Carrega a imagem e prepara texturas quando a origem ou o tamanho máximo mudam.
  useEffect(() => {
    let cancelled = false
    const img = new Image()
    img.onload = () => {
      if (cancelled || !canvasRef.current) return
      try {
        const s = Math.min(1, params.max_side / Math.max(img.width, img.height))
        const w = Math.max(1, Math.round(img.width * s))
        const h = Math.max(1, Math.round(img.height * s))
        const canvas = canvasRef.current
        canvas.width = w
        canvas.height = h
        const gl = canvas.getContext('webgl2', { preserveDrawingBuffer: true })
        if (!gl) throw new Error('WebGL2 indisponível neste navegador')
        const scratch = document.createElement('canvas')
        scratch.width = w
        scratch.height = h
        scratch.getContext('2d')!.drawImage(img, 0, 0, w, h)
        const prog = compile(gl)
        const buf = gl.createBuffer()
        gl.bindBuffer(gl.ARRAY_BUFFER, buf)
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), gl.STATIC_DRAW)
        const loc = gl.getAttribLocation(prog, 'a_pos')
        gl.enableVertexAttribArray(loc)
        gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0)
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
        const ping: [WebGLTexture, WebGLTexture] = [makeTex(gl, w, h), makeTex(gl, w, h)]
        const fbo = ping.map((t) => {
          const f = gl.createFramebuffer()!
          gl.bindFramebuffer(gl.FRAMEBUFFER, f)
          gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0)
          return f
        }) as [WebGLFramebuffer, WebGLFramebuffer]
        stateRef.current = { gl, prog, src: makeTex(gl, w, h, scratch), ping, fbo, w, h }
        setError(null)
        setReady((r) => r + 1)
      } catch (e) {
        setError((e as Error).message)
      }
    }
    img.onerror = () => setError('não foi possível carregar a imagem')
    img.src = src
    return () => {
      cancelled = true
    }
  }, [src, params.max_side])

  // Renderiza a cadeia de operações a cada mudança de parâmetros.
  useEffect(() => {
    const st = stateRef.current
    if (!st) return
    const { gl, prog, w, h } = st
    gl.useProgram(prog)
    gl.viewport(0, 0, w, h)
    const U = (name: string) => gl.getUniformLocation(prog, name)
    gl.uniform2f(U('u_res'), w, h)
    gl.activeTexture(gl.TEXTURE0)
    gl.uniform1i(U('u_tex'), 0)

    let input = st.src
    let k = 0
    params.operations.forEach((op, i) => {
      const code = OP_CODE[op.op]
      if (!code) return
      const u = uniformsFor(op)
      gl.bindFramebuffer(gl.FRAMEBUFFER, st.fbo[k])
      gl.bindTexture(gl.TEXTURE_2D, input)
      gl.uniform1i(U('u_op'), code)
      gl.uniform1i(U('u_flip'), 0)
      gl.uniform1f(U('u_seed'), (params.seed % 9973) + i * 17.31 + 0.5)
      gl.uniform4fv(U('u_a'), u.a)
      gl.uniform4fv(U('u_b'), u.b)
      if (u.pal) {
        const pal = new Float32Array(48)
        pal.set(u.pal.slice(0, 48))
        gl.uniform3fv(U('u_pal'), pal)
        gl.uniform1i(U('u_npal'), Math.min(16, u.pal.length / 3))
      }
      gl.drawArrays(gl.TRIANGLES, 0, 6)
      input = st.ping[k]
      k = 1 - k
    })
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    gl.bindTexture(gl.TEXTURE_2D, input)
    gl.uniform1i(U('u_op'), 0)
    gl.uniform1i(U('u_flip'), 1)
    gl.drawArrays(gl.TRIANGLES, 0, 6)
  }, [params, ready])

  const skipped = [...new Set(params.operations.filter((o) => PREVIEW_UNSUPPORTED.includes(o.op)).map((o) => o.op))]
  return (
    <div className="preview-wrap">
      <canvas ref={canvasRef} aria-label="Preview do gerador (aproximado)" />
      {error && <div className="preview-note error">{error}</div>}
      {!error && (
        <div className="preview-note">
          preview aproximado (GLSL){skipped.length > 0 && ` · ignorado no preview: ${skipped.join(', ')}`}
        </div>
      )}
    </div>
  )
}
