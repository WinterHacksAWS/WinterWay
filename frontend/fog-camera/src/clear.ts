// Removes the fog found by fog.ts from the full-size picture, on the GPU.
import type { Fog } from "./fog.ts";

const CORNERS = `#version 300 es
out vec2 at;
void main() { at = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(at * 2.0 - 1.0, 0.0, 1.0); at.y = 1.0 - at.y; }`;

const CLEAR = `#version 300 es
precision highp float;
in vec2 at; out vec4 colour;
uniform sampler2D picture, coefficients; uniform vec3 light; uniform float strength;
void main() {
  vec3 seen = texture(picture, at).rgb;
  vec2 k = texture(coefficients, at).rg;
  float through = clamp(k.x * dot(seen, vec3(0.299, 0.587, 0.114)) + k.y, 0.0, 1.0);
  through = max(1.0 - strength * (1.0 - through), 0.15); // Beyond this there is only noise left to amplify.
  colour = vec4((seen - light) / through + light, 1.0);
}`;

export type Picture = HTMLImageElement | HTMLVideoElement | HTMLCanvasElement | ImageBitmap;

export class Clearer {
  private gl: WebGL2RenderingContext;
  private uniforms: Record<string, WebGLUniformLocation | null> = {};
  private textures: WebGLTexture[];

  constructor(readonly canvas: HTMLCanvasElement) {
    // The detector reads the canvas after it is drawn, so the drawing is kept.
    const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, preserveDrawingBuffer: true });
    if (!gl) throw new Error("WebGL 2 is not available");
    this.gl = gl;
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, CORNERS], [gl.FRAGMENT_SHADER, CLEAR]] as const) {
      const shader = gl.createShader(type)!;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`The filter can't start: ${gl.getProgramInfoLog(program)}`);
    gl.useProgram(program);
    for (const name of ["picture", "coefficients", "light", "strength"]) this.uniforms[name] = gl.getUniformLocation(program, name);
    this.textures = [0, 1].map((unit) => {
      const texture = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
      for (const size of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, size, gl.LINEAR);
      return texture;
    });
    gl.uniform1i(this.uniforms.picture!, 0);
    gl.uniform1i(this.uniforms.coefficients!, 1);
  }

  /** @param strength 0 shows the picture as it is, 1 removes all the fog it can */
  draw(picture: Picture, width: number, height: number, fog: Fog, strength: number) {
    const { gl, uniforms, canvas } = this;
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    gl.viewport(0, 0, width, height);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.textures[0]!);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, picture);
    const pairs = new Float32Array(fog.a.length * 2);
    fog.a.forEach((a, i) => { pairs[i * 2] = a; pairs[i * 2 + 1] = fog.b[i]!; });
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.textures[1]!);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RG16F, fog.width, fog.height, 0, gl.RG, gl.FLOAT, pairs);
    gl.uniform3f(uniforms.light!, ...fog.light);
    gl.uniform1f(uniforms.strength!, strength);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
