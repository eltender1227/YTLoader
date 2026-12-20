#version 450
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNor;
layout(push_constant) uniform PC { mat4 mvp; vec4 r0; vec4 r1; vec4 r2; vec4 col; } pc;
layout(location = 0) out vec4 vCol;
void main() {
    vec3 n = normalize(mat3(pc.r0.xyz, pc.r1.xyz, pc.r2.xyz) * aNor);
    float l = 0.35 + 0.65 * max(dot(n, normalize(vec3(0.4, 0.8, 0.6))), 0.0);
    vCol = vec4(pc.col.rgb * l, 1.0);
    gl_Position = pc.mvp * vec4(aPos, 1.0);
}
