(() => {
  const canvas = document.getElementById("astra-cosmos-canvas");
  if (!canvas || !window.THREE) return;

  const THREE = window.THREE;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
  } catch (error) {
    canvas.style.display = "none";
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.65));
  renderer.setClearColor(0x030610, 0);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(39, 1, 0.1, 150);
  camera.position.set(0, 0, 18);

  // Deep-space nebula: a procedural shader, not a flat background image.
  const nebula = new THREE.Mesh(
    new THREE.PlaneGeometry(150, 90),
    new THREE.ShaderMaterial({
      uniforms: { uTime: { value: 0 } },
      vertexShader: `
        varying vec2 vUv;
        void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }
      `,
      fragmentShader: `
        precision highp float;
        varying vec2 vUv;
        uniform float uTime;
        float hash(vec2 p){ return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
        float noise(vec2 p){
          vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
          return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),f.x),f.y);
        }
        float fbm(vec2 p){
          float v=0.0,a=.5;
          for(int i=0;i<5;i++){ v+=a*noise(p); p*=2.03; a*=.5; }
          return v;
        }
        void main(){
          vec2 p=(vUv-.5)*vec2(1.65,1.0);
          float n=fbm(p*3.4+vec2(uTime*.012,-uTime*.006));
          float cloud=smoothstep(.42,.79,n)*smoothstep(.08,.72,1.0-length(p*vec2(.9,1.2)));
          float filament=pow(max(0.0,fbm(p*7.0+vec2(.3,-.2))-.48),2.0);
          vec3 ink=vec3(.008,.014,.032);
          vec3 blue=vec3(.018,.075,.15);
          vec3 violet=vec3(.085,.035,.13);
          vec3 teal=vec3(.025,.15,.18);
          vec3 col=ink+blue*cloud*.9+violet*cloud*.45+teal*filament*.25;
          float vignette=smoothstep(1.1,.12,length(p*vec2(.8,1.1)));
          gl_FragColor=vec4(col*vignette,1.0);
        }
      `,
      depthWrite: false
    })
  );
  nebula.position.set(0, 0, -65);
  scene.add(nebula);

  const starCount = 5200;
  const positions = new Float32Array(starCount * 3);
  const sizes = new Float32Array(starCount);
  const brightness = new Float32Array(starCount);
  for (let i=0;i<starCount;i++) {
    const radius=20+Math.random()*95;
    const theta=Math.random()*Math.PI*2;
    const z=-15+Math.random()*-85;
    positions[i*3]=Math.cos(theta)*radius;
    positions[i*3+1]=Math.sin(theta)*radius*.62;
    positions[i*3+2]=z;
    sizes[i]=Math.random();
    brightness[i]=.25+Math.random()*.75;
  }
  const starGeometry=new THREE.BufferGeometry();
  starGeometry.setAttribute("position",new THREE.BufferAttribute(positions,3));
  starGeometry.setAttribute("aSize",new THREE.BufferAttribute(sizes,1));
  starGeometry.setAttribute("aBrightness",new THREE.BufferAttribute(brightness,1));
  const starMaterial=new THREE.ShaderMaterial({
    transparent:true, depthWrite:false, uniforms:{uTime:{value:0}},
    vertexShader:`
      attribute float aSize; attribute float aBrightness;
      varying float vBrightness; uniform float uTime;
      void main(){
        vec4 mv=modelViewMatrix*vec4(position,1.0);
        gl_Position=projectionMatrix*mv;
        gl_PointSize=(.45+aSize*1.1)*(45.0/-mv.z);
        vBrightness=aBrightness*(.82+.18*sin(uTime*1.4+aSize*30.0));
      }`,
    fragmentShader:`
      varying float vBrightness;
      void main(){
        vec2 p=gl_PointCoord-.5;
        float d=length(p);
        float alpha=(1.0-smoothstep(.12,.5,d))*vBrightness;
        gl_FragColor=vec4(.68,.82,1.0,alpha);
      }`
  });
  const stars=new THREE.Points(starGeometry,starMaterial);
  scene.add(stars);

  const planetGroup=new THREE.Group();
  planetGroup.position.set(6.25,.1,-6.4);
  scene.add(planetGroup);

  const planetMaterial=new THREE.ShaderMaterial({
    uniforms:{uTime:{value:0}},
    vertexShader:`
      varying vec3 vNormal; varying vec3 vPosition; varying vec2 vUv;
      void main(){
        vUv=uv; vNormal=normalize(normalMatrix*normal);
        vPosition=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);
      }`,
    fragmentShader:`
      precision highp float;
      varying vec3 vNormal; varying vec3 vPosition; varying vec2 vUv;
      uniform float uTime;
      float hash(vec3 p){ return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453); }
      float noise(vec3 p){
        vec3 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
        return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
                   mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
      }
      float fbm(vec3 p){ float v=0.0,a=.5; for(int i=0;i<5;i++){v+=a*noise(p);p*=2.02;a*=.5;} return v; }
      void main(){
        vec3 n=normalize(vNormal);
        vec3 p=normalize(vPosition);
        float continents=fbm(p*5.2+vec3(0.,uTime*.008,0.));
        float ridges=fbm(p*vec3(13.,7.,13.)+vec3(2.,0.,1.));
        float clouds=fbm(p*18.0+vec3(uTime*.018,0.,uTime*.009));
        float land=smoothstep(.49,.61,continents+ridges*.12);
        vec3 ocean=mix(vec3(.012,.055,.105),vec3(.025,.16,.22),smoothstep(.28,.76,ridges));
        vec3 earth=mix(vec3(.10,.19,.22),vec3(.42,.49,.43),smoothstep(.38,.72,ridges));
        vec3 surface=mix(ocean,earth,land);
        surface=mix(surface,vec3(.48,.63,.68),smoothstep(.65,.82,clouds)*.18);
        vec3 lightDir=normalize(vec3(-.72,.48,.75));
        float diffuse=max(dot(n,lightDir),0.0);
        float rim=pow(1.0-max(dot(n,vec3(0.,0.,1.)),0.0),3.0);
        float night= smoothstep(-.22,.38,dot(n,lightDir));
        vec3 lit=surface*(.13+.95*diffuse)*night+surface*.10;
        lit+=vec3(.12,.32,.48)*rim*.36;
        float spec=pow(max(dot(reflect(-lightDir,n),vec3(0.,0.,1.)),0.0),28.0);
        lit+=vec3(.32,.56,.72)*spec*.18;
        gl_FragColor=vec4(lit,1.0);
      }`
  });
  const planet=new THREE.Mesh(new THREE.SphereGeometry(4.35,128,128),planetMaterial);
  planetGroup.add(planet);

  const atmosphere=new THREE.Mesh(
    new THREE.SphereGeometry(4.48,96,96),
    new THREE.ShaderMaterial({
      transparent:true, side:THREE.BackSide, depthWrite:false,
      vertexShader:`
        varying vec3 vNormal; varying vec3 vView;
        void main(){
          vec4 mv=modelViewMatrix*vec4(position,1.0);
          vNormal=normalize(normalMatrix*normal); vView=normalize(-mv.xyz);
          gl_Position=projectionMatrix*mv;
        }`,
      fragmentShader:`
        varying vec3 vNormal; varying vec3 vView;
        void main(){
          float rim=pow(1.0-max(dot(normalize(vNormal),normalize(vView)),0.0),2.2);
          gl_FragColor=vec4(.20,.58,.88,rim*.58);
        }`
    })
  );
  planetGroup.add(atmosphere);

  const halo=new THREE.Mesh(
    new THREE.SphereGeometry(4.72,64,64),
    new THREE.MeshBasicMaterial({color:0x347eb4,transparent:true,opacity:.045,side:THREE.BackSide,depthWrite:false})
  );
  planetGroup.add(halo);

  const ring=new THREE.Mesh(
    new THREE.RingGeometry(5.15,7.05,180),
    new THREE.MeshBasicMaterial({color:0x9ac9e5,transparent:true,opacity:.13,side:THREE.DoubleSide,depthWrite:false})
  );
  ring.rotation.set(1.19,.18,-.24);
  planetGroup.add(ring);

  // Fine orbital dust gives the planet scale and motion without competing with the conversation.
  const dustCount=850;
  const dustPositions=new Float32Array(dustCount*3);
  const dustColors=new Float32Array(dustCount*3);
  for(let i=0;i<dustCount;i++){
    const angle=Math.random()*Math.PI*2;
    const radius=5.25+Math.random()*1.75;
    dustPositions[i*3]=Math.cos(angle)*radius;
    dustPositions[i*3+1]=(Math.random()-.5)*.12;
    dustPositions[i*3+2]=Math.sin(angle)*radius*.34;
    const tint=.55+Math.random()*.45;
    dustColors[i*3]=.48*tint; dustColors[i*3+1]=.68*tint; dustColors[i*3+2]=.86*tint;
  }
  const dustGeometry=new THREE.BufferGeometry();
  dustGeometry.setAttribute("position",new THREE.BufferAttribute(dustPositions,3));
  dustGeometry.setAttribute("color",new THREE.BufferAttribute(dustColors,3));
  const dust=new THREE.Points(dustGeometry,new THREE.PointsMaterial({size:1.1,vertexColors:true,transparent:true,opacity:.48,depthWrite:false,sizeAttenuation:true}));
  planetGroup.add(dust);

  const resize=()=>{
    const width=Math.max(1,canvas.clientWidth),height=Math.max(1,canvas.clientHeight);
    renderer.setSize(width,height,false);
    camera.aspect=width/height;
    camera.position.x=width<760?1.4:0;
    camera.fov=width<760?48:39;
    camera.updateProjectionMatrix();
    planetGroup.position.x=width<760?5.5:6.25;
    planetGroup.scale.setScalar(width<760?.76:1);
  };
  const observer=new ResizeObserver(resize);
  observer.observe(canvas);
  resize();

  let raf=0,elapsed=0;
  const render=()=>{
    if(!document.hidden){
      elapsed+=.008;
      nebula.material.uniforms.uTime.value=elapsed;
      starMaterial.uniforms.uTime.value=elapsed;
      if(!reducedMotion){
        planet.rotation.y+=.0008;
        ring.rotation.z+=.00009;
        dust.rotation.y-=.00012;
        planetGroup.position.y=Math.sin(elapsed*.25)*.08;
      }
    }
    renderer.render(scene,camera);
    if(!reducedMotion) raf=requestAnimationFrame(render);
  };
  render();
  document.addEventListener("visibilitychange",()=>{ if(!document.hidden&&!reducedMotion&&!raf) render(); });
})();
