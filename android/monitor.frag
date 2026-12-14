#version 450
layout(location=0) in vec2 uv;
layout(location=0) out vec4 color;
void main(){
    vec3 ink=vec3(.032,.087,.14);
    vec3 aqua=vec3(.185,.85,.755);
    vec3 blue=vec3(.22,.42,.94);
    vec3 gold=vec3(1.,.72,.32);
    vec3 c=ink;
    // Three measured color bars are part of the frame, not Android overlays.
    if(uv.y>.934) {
        c=uv.x<1./3.?aqua:uv.x<2./3.?blue:gold;
    } else {
        vec2 grid=abs(fract(uv*vec2(28.,12.))-.5);
        c+=.044*smoothstep(.47,.5,max(grid.x,grid.y));
        for(int i=0;i<32;i++) {
            float t=float(i)/31.;
            float x=uv.x*7.+t*1.7;
            float y=.46+.18*sin(x)+.09*cos(1.6*x+t)+.27*(t-.5);
            float d=abs(uv.y-y);
            vec3 rgb=mix(blue,aqua,t);
            c+=rgb*(.03*exp(-d*25.)+.42*exp(-d*300.));
        }
        c+=.05*vec3(0.,1.,.85)*pow(uv.x,3.);
    }
    color=vec4(c,1.);
}
