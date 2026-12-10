/** The bark's furrows as a texture, drawn once on the renderer that will use it. */
import { GLSL3, HalfFloatType, Mesh, OrthographicCamera, PlaneGeometry, RepeatWrapping, ShaderMaterial, WebGLRenderTarget, type WebGLRenderer } from "three";
import { BARK_FRAGMENT, BARK_VERTEX } from "./shaders.ts";

export function bakeBark(renderer: WebGLRenderer, small: boolean): WebGLRenderTarget {
  const bark = new WebGLRenderTarget(small ? 2048 : 4096, 512, { type: HalfFloatType, wrapS: RepeatWrapping, depthBuffer: false });
  const draw = new ShaderMaterial({ glslVersion: GLSL3, vertexShader: BARK_VERTEX, fragmentShader: BARK_FRAGMENT, depthTest: false });
  const sheet = new Mesh(new PlaneGeometry(2, 2), draw);
  sheet.frustumCulled = false;
  renderer.setRenderTarget(bark);
  renderer.render(sheet, new OrthographicCamera());
  renderer.setRenderTarget(null);
  sheet.geometry.dispose();
  draw.dispose();
  return bark;
}
