// Draws the picture the person sees, on the GPU: steadies, clears, adds contrast, then optional lines and cartoon.
// The detector does not use this. It gets the simpler picture from clear.ts, which is the one we measured.
import type { Picture } from "./clear.ts";
import type { Fog } from "./fog.ts";
import type { Settings } from "./settings.ts";

const CORNERS = `#version 300 es
out vec2 at;
void main() { at = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(at * 2.0 - 1.0, 0.0, 1.0); }`;

const START = `#version 300 es
precision highp float;
in vec2 at; out vec4 colour;
uniform vec2 pixel; // The size of one pixel of the first texture.
float bright(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
`;

const PASSES = {
  // Mixes each new frame with the ones before. Pictures arrive top row first, textures are bottom row first.
  steady: `uniform sampler2D before, picture; uniform float steady;
void main() { colour = vec4(mix(texture(picture, vec2(at.x, 1.0 - at.y)).rgb, texture(before, at).rgb, steady), 1.0); }`,

  // Removes grain without crossing edges, then the fog.
  clear: `uniform sampler2D seen, coefficients; uniform vec3 light; uniform float fog, smoothing;
void main() {
  vec3 here = texture(seen, at).rgb;
  vec2 k = texture(coefficients, vec2(at.x, 1.0 - at.y)).rg;
  float through = max(1.0 - fog * (1.0 - clamp(k.x * bright(here) + k.y, 0.0, 1.0)), 0.12);
  if (smoothing > 0.0) {
    vec3 sum = here; float weight = 1.0, limit = 0.07 * smoothing * through + 0.004;
    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
      if (x == 0 && y == 0) continue;
      vec3 near = texture(seen, at + vec2(x, y) * 1.5 * pixel).rgb, gap = near - here;
      float w = exp(-dot(gap, gap) / (2.0 * limit * limit) - float(x * x + y * y) / 6.0);
      sum += near * w; weight += w;
    }
    here = mix(here, sum / weight, smoothing);
  }
  colour = vec4(clamp((here - light) / through + light, 0.0, 1.0), through);
}`,

  // Average brightness and average squared brightness of each 8 x 8 block.
  measure: `uniform sampler2D cleared;
void main() {
  vec2 sum = vec2(0.0);
  for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) {
    float b = bright(texture(cleared, at + (vec2(x, y) * 2.0 - 3.0) * pixel).rgb);
    sum += vec2(b, b * b);
  }
  colour = vec4(sum / 16.0, 0.0, 1.0);
}`,

  blur: `uniform sampler2D blocks; uniform vec2 along;
void main() {
  vec4 sum = vec4(0.0); float weight = 0.0;
  for (int i = -6; i <= 6; i++) { float w = exp(-float(i * i) / 18.0); sum += texture(blocks, at + float(i) * along * pixel) * w; weight += w; }
  colour = sum / weight;
}`,

  // More contrast where there is little, less difference between bright and dark areas.
  enhance: `uniform sampler2D cleared, blocks; uniform float contrast, even, exposure, gamma, grey;
void main() {
  vec4 pixelHere = texture(cleared, at);
  vec3 here = pixelHere.rgb;
  vec2 area = texture(blocks, at).rg;
  float b = bright(here), spread = sqrt(max(area.y - area.x * area.x, 0.0));
  float lit = smoothstep(0.015, 0.1, area.x); // Darkness holds only noise.
  float grain = 0.004 / pixelHere.a; // Clearing fog makes grain stronger too. Don't add contrast to that.
  float gain = mix(1.0, clamp(0.11 / (spread + 0.005), 1.0, contrast), lit * smoothstep(grain, 5.0 * grain, spread));
  float now = max(mix(area.x, 0.45, even * lit) + (b - area.x) * gain, 0.0);
  vec3 result = now + (here - b) * min(now / max(b, 0.02), 1.6) * (1.0 - grey);
  colour = vec4(pow(clamp(result * exposure, 0.0, 1.0), vec3(gamma)), 1.0);
}`,

  // Kuwahara filter: each pixel takes the colour of its calmest neighbouring corner, which leaves flat areas with firm edges.
  flatten: `uniform sampler2D enhanced; uniform float flatness;
void main() {
  int r = int(round(1.0 + 5.0 * flatness));
  float least = 1e9, n = float((r + 1) * (r + 1));
  for (int corner = 0; corner < 4; corner++) {
    vec2 side = vec2(corner % 2 * 2 - 1, corner / 2 * 2 - 1);
    vec3 sum = vec3(0.0); float squares = 0.0;
    for (int y = 0; y <= r; y++) for (int x = 0; x <= r; x++) {
      vec3 near = texture(enhanced, at + vec2(x, y) * side * 2.0 * pixel).rgb;
      sum += near; squares += dot(near, near);
    }
    vec3 mean = sum / n; float change = squares / n - dot(mean, mean);
    if (change < least) { least = change; colour = vec4(mean, 1.0); }
  }
}`,

  finish: `uniform sampler2D enhanced, flattened; uniform float lines, cartoon, tones, outline, unit;
float flatAt(vec2 move) { return bright(texture(flattened, at + move * unit * pixel).rgb); }
float lineAt(vec2 move) { return bright(texture(enhanced, at + move * unit * pixel).rgb); }
void main() {
  vec3 result = texture(enhanced, at).rgb;
  if (cartoon > 0.5) {
    vec3 paint = texture(flattened, at).rgb;
    float b = bright(paint), steps = b * tones, shade = (floor(steps) + smoothstep(0.35, 0.65, fract(steps))) / tones;
    result = paint * shade / max(b, 0.02);
    float across = flatAt(vec2(2, 0)) - flatAt(vec2(-2, 0)), down = flatAt(vec2(0, 2)) - flatAt(vec2(0, -2));
    result *= 1.0 - outline * smoothstep(0.08, 0.22, length(vec2(across, down)));
  }
  if (lines > 0.0) {
    // Paint on a road is brighter than the road on both sides of it, and goes on in one direction.
    float ridge = 0.0;
    for (int i = 0; i < 8; i++) {
      float turn = float(i) * 0.392699; vec2 way = vec2(cos(turn), sin(turn)), along = vec2(-way.y, way.x);
      for (int j = 0; j < 2; j++) {
        vec2 side = way * (j == 0 ? 5.0 : 11.0);
        float least = 1.0;
        for (int k = -2; k <= 2; k++) {
          vec2 spot = along * float(k) * 5.0;
          least = min(least, lineAt(spot) - max(lineAt(spot + side), lineAt(spot - side)));
        }
        ridge = max(ridge, least);
      }
    }
    result = mix(result, vec3(1.0, 0.82, 0.12), lines * smoothstep(0.05, 0.14, ridge));
  }
  colour = vec4(result, 1.0);
}`,
};

type Pass = keyof typeof PASSES;
interface Target { texture: WebGLTexture; frame: WebGLFramebuffer; width: number; height: number }

export class Look {
  private gl: WebGL2RenderingContext;
  private programs = {} as Record<Pass, WebGLProgram>;
  private picture: WebGLTexture;
  private coefficients: WebGLTexture;
  private targets: Record<"now" | "before" | "cleared" | "blocks" | "spare" | "enhanced" | "flattened", Target> | null = null;
  private fresh = true;

  constructor(readonly canvas: HTMLCanvasElement) {
    const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, preserveDrawingBuffer: true });
    if (!gl || !(gl.getExtension("EXT_color_buffer_float") ?? gl.getExtension("EXT_color_buffer_half_float"))) throw new Error("WebGL 2 is not available");
    this.gl = gl;
    for (const [name, source] of Object.entries(PASSES)) {
      const program = gl.createProgram();
      for (const [type, text] of [[gl.VERTEX_SHADER, CORNERS], [gl.FRAGMENT_SHADER, START + source]] as const) {
        const shader = gl.createShader(type)!;
        gl.shaderSource(shader, text);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(`${name}: ${gl.getShaderInfoLog(shader)}`);
      }
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`${name}: ${gl.getProgramInfoLog(program)}`);
      this.programs[name as Pass] = program;
    }
    this.picture = this.texture();
    this.coefficients = this.texture();
  }

  /** The next frame belongs to a new picture, so it is not mixed with the last one. */
  forget() { this.fresh = true; }

  draw(picture: Picture, width: number, height: number, fog: Fog, s: Settings) {
    const { gl, canvas } = this;
    if (!this.targets || canvas.width !== width || canvas.height !== height) this.resize(width, height);
    const t = this.targets!;
    gl.bindTexture(gl.TEXTURE_2D, this.picture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, picture);
    const pairs = new Float32Array(fog.a.length * 2);
    fog.a.forEach((a, i) => { pairs[i * 2] = a; pairs[i * 2 + 1] = fog.b[i]!; });
    gl.bindTexture(gl.TEXTURE_2D, this.coefficients);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RG16F, fog.width, fog.height, 0, gl.RG, gl.FLOAT, pairs);

    [t.now, t.before] = [t.before, t.now];
    const full = [1 / width, 1 / height], small = [1 / t.blocks.width, 1 / t.blocks.height];
    this.run("steady", t.now, { before: t.before.texture, picture: this.picture }, { steady: this.fresh ? 0 : s.steady });
    this.fresh = false;
    this.run("clear", t.cleared, { seen: t.now.texture, coefficients: this.coefficients }, { pixel: full, light: fog.light, fog: s.fog, smoothing: s.smooth });
    this.run("measure", t.blocks, { cleared: t.cleared.texture }, { pixel: full });
    this.run("blur", t.spare, { blocks: t.blocks.texture }, { pixel: small, along: [1, 0] });
    this.run("blur", t.blocks, { blocks: t.spare.texture }, { pixel: small, along: [0, 1] });
    this.run("enhance", t.enhanced, { cleared: t.cleared.texture, blocks: t.blocks.texture }, { contrast: s.contrast, even: s.even, exposure: s.exposure, gamma: s.gamma, grey: s.grey });
    if (s.cartoon) this.run("flatten", t.flattened, { enhanced: t.enhanced.texture }, { pixel: full, flatness: s.flat });
    this.run("finish", null, { enhanced: t.enhanced.texture, flattened: t.flattened.texture }, {
      pixel: full, unit: Math.max(width, height) / 1280, lines: s.lines, cartoon: s.cartoon, tones: s.tones, outline: s.outline,
    });
  }

  private run(pass: Pass, to: Target | null, textures: Record<string, WebGLTexture>, numbers: Record<string, number | readonly number[]>) {
    const { gl } = this, program = this.programs[pass];
    gl.useProgram(program);
    Object.entries(textures).forEach(([name, texture], unit) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.uniform1i(gl.getUniformLocation(program, name), unit);
    });
    for (const [name, value] of Object.entries(numbers)) {
      const place = gl.getUniformLocation(program, name);
      if (typeof value === "number") gl.uniform1f(place, value);
      else if (value.length === 2) gl.uniform2fv(place, value);
      else gl.uniform3fv(place, value);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, to?.frame ?? null);
    gl.viewport(0, 0, to?.width ?? this.canvas.width, to?.height ?? this.canvas.height);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.activeTexture(gl.TEXTURE0);
  }

  private texture(): WebGLTexture {
    const { gl } = this, texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
    for (const size of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, size, gl.LINEAR);
    return texture;
  }

  private resize(width: number, height: number) {
    const { gl } = this;
    for (const old of Object.values(this.targets ?? {})) { gl.deleteTexture(old.texture); gl.deleteFramebuffer(old.frame); }
    Object.assign(this.canvas, { width, height });
    const target = (shrink: number): Target => {
      const w = Math.ceil(width / shrink), h = Math.ceil(height / shrink), texture = this.texture(), frame = gl.createFramebuffer();
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, w, h);
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
      return { texture, frame, width: w, height: h };
    };
    this.targets = { now: target(1), before: target(1), cleared: target(1), blocks: target(8), spare: target(8), enhanced: target(1), flattened: target(2) };
    this.fresh = true;
  }
}
