(() => {
  const canvas = document.getElementById("astra-cosmos-canvas");
  if (!canvas || !window.THREE) return;

  const THREE = window.THREE;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas, alpha: true, antialias: true, powerPreference: "high-performance"
    });
  } catch (error) {
    canvas.style.display = "none";
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setClearColor(0x05080d, 0);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(39, 1, 0.1, 180);
  camera.position.set(0, 0, 18);

  // A layered deep-space field gives the welcome screen depth without relying on a static backdrop.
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
        float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
        float noise(vec2 p){
          vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
          return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),f.x),f.y);
        }
        float fbm(vec2 p){float v=0.0,a=.5;for(int i=0;i<5;i++){v+=a*noise(p);p*=2.03;a*=.5;}return v;}
        void main(){
          vec2 p=(vUv-.5)*vec2(1.7,1.0);
          float n=fbm(p*3.2+vec2(uTime*.008,-uTime*.004));
          float cloud=smoothstep(.43,.78,n)*smoothstep(.05,.8,1.0-length(p*vec2(.9,1.2)));
          float filament=pow(max(0.0,fbm(p*8.0+vec2(.2,-.3))-.5),2.0);
          vec3 col=vec3(.008,.011,.018)+vec3(.055,.078,.105)*cloud+vec3(.11,.072,.045)*cloud*.28+vec3(.07,.12,.15)*filament*.2;
          float vignette=smoothstep(1.1,.08,length(p*vec2(.85,1.1)));
          gl_FragColor=vec4(col*vignette,1.0);
        }
      `,
      depthWrite: false
    })
  );
  nebula.position.set(0, 0, -75);
  scene.add(nebula);

  const starCount = 3800;
  const starPositions = new Float32Array(starCount * 3);
  const starSizes = new Float32Array(starCount);
  const starBrightness = new Float32Array(starCount);
  for (let i = 0; i < starCount; i++) {
    const radius = 18 + Math.random() * 105;
    const angle = Math.random() * Math.PI * 2;
    starPositions[i * 3] = Math.cos(angle) * radius;
    starPositions[i * 3 + 1] = Math.sin(angle) * radius * .64;
    starPositions[i * 3 + 2] = -12 - Math.random() * 100;
    starSizes[i] = Math.random();
    starBrightness[i] = .22 + Math.random() * .78;
  }
  const starGeometry = new THREE.BufferGeometry();
  starGeometry.setAttribute("position", new THREE.BufferAttribute(starPositions, 3));
  starGeometry.setAttribute("aSize", new THREE.BufferAttribute(starSizes, 1));
  starGeometry.setAttribute("aBrightness", new THREE.BufferAttribute(starBrightness, 1));
  const starMaterial = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { uTime: { value: 0 } },
    vertexShader: `
      attribute float aSize; attribute float aBrightness;
      varying float vBrightness; uniform float uTime;
      void main(){
        vec4 mv=modelViewMatrix*vec4(position,1.0);
        gl_Position=projectionMatrix*mv;
        gl_PointSize=(.45+aSize*1.05)*(43.0/-mv.z);
        vBrightness=aBrightness*(.86+.14*sin(uTime*1.15+aSize*28.0));
      }`,
    fragmentShader: `
      varying float vBrightness;
      void main(){
        float d=length(gl_PointCoord-.5);
        float alpha=(1.0-smoothstep(.12,.5,d))*vBrightness;
        gl_FragColor=vec4(.82,.85,.88,alpha);
      }`
  });
  scene.add(new THREE.Points(starGeometry, starMaterial));

  const ambient = new THREE.AmbientLight(0x9aa7b5, .58);
  scene.add(ambient);
  const sunlight = new THREE.DirectionalLight(0xffe7c6, 2.0);
  sunlight.position.set(-8, 5, 10);
  scene.add(sunlight);

  const earthGroup = new THREE.Group();
  earthGroup.position.set(6.1, .05, -6.8);
  scene.add(earthGroup);

  // Public Three.js planetary maps provide real surface detail instead of a smooth CSS-like sphere.
  const loader = new THREE.TextureLoader();
  loader.setCrossOrigin("anonymous");
  const loadTexture = (url, color = false) => {
    const texture = loader.load(url, undefined, undefined, () => {});
    if (color && "colorSpace" in texture) texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  };
  const earthMap = loadTexture("https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg", true);
  const earthNormal = loadTexture("https://threejs.org/examples/textures/planets/earth_normal_2048.jpg");
  const earthSpecular = loadTexture("https://threejs.org/examples/textures/planets/earth_specular_2048.jpg");
  const earthClouds = loadTexture("https://threejs.org/examples/textures/planets/earth_clouds_1024.png", true);
  const earth = new THREE.Mesh(
    new THREE.SphereGeometry(4.25, 112, 112),
    new THREE.MeshPhongMaterial({
      map: earthMap, normalMap: earthNormal, specularMap: earthSpecular,
      specular: new THREE.Color(0x66717b), shininess: 17
    })
  );
  earthGroup.add(earth);

  const clouds = new THREE.Mesh(
    new THREE.SphereGeometry(4.29, 96, 96),
    new THREE.MeshPhongMaterial({
      map: earthClouds, transparent: true, opacity: .28,
      depthWrite: false, blending: THREE.AdditiveBlending
    })
  );
  earthGroup.add(clouds);

  const atmosphere = new THREE.Mesh(
    new THREE.SphereGeometry(4.42, 96, 96),
    new THREE.ShaderMaterial({
      transparent: true, side: THREE.BackSide, depthWrite: false,
      vertexShader: `
        varying vec3 vNormal; varying vec3 vView;
        void main(){vec4 mv=modelViewMatrix*vec4(position,1.0);vNormal=normalize(normalMatrix*normal);vView=normalize(-mv.xyz);gl_Position=projectionMatrix*mv;}
      `,
      fragmentShader: `
        varying vec3 vNormal; varying vec3 vView;
        void main(){
          float rim=pow(1.0-max(dot(normalize(vNormal),normalize(vView)),0.0),2.35);
          gl_FragColor=vec4(.48,.62,.72,rim*.48);
        }
      `
    })
  );
  earthGroup.add(atmosphere);

  // A smaller lunar body creates a sense of scale; both objects remain illustrative 3D assets.
  const moonGroup = new THREE.Group();
  moonGroup.position.set(-10.5, 3.2, -18);
  scene.add(moonGroup);
  const moonMap = loadTexture("https://threejs.org/examples/textures/planets/moon_1024.jpg", true);
  const moon = new THREE.Mesh(
    new THREE.SphereGeometry(1.22, 64, 64),
    new THREE.MeshStandardMaterial({ map: moonMap, roughness: 1, metalness: 0 })
  );
  moonGroup.add(moon);

  const resize = () => {
    const width = Math.max(1, canvas.clientWidth);
    const height = Math.max(1, canvas.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.fov = width < 760 ? 48 : 39;
    camera.updateProjectionMatrix();
    earthGroup.position.x = width < 760 ? 5.1 : 6.1;
    earthGroup.scale.setScalar(width < 760 ? .68 : 1);
    moonGroup.visible = width > 600;
    renderer.render(scene, camera);
  };
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  resize();

  let raf = 0;
  let elapsed = 0;
  let paused = reducedMotion;
  let pointerX = 0, pointerY = 0, dragStart = null;
  const updateButton = () => {
    const button = document.getElementById("scene-toggle");
    if (!button) return;
    button.setAttribute("aria-pressed", String(paused));
    button.setAttribute("aria-label", paused ? "Resume cosmic scene" : "Pause cosmic scene");
    const label = button.querySelector("span:last-child");
    if (label) label.textContent = paused ? "SCENE PAUSED" : "SCENE MOTION";
  };
  const active = () => document.body.classList.contains("investigation-mode") && !document.hidden && !paused;
  const render = () => {
    raf = 0;
    if (!active()) {
      renderer.render(scene, camera);
      return;
    }
    elapsed += .008;
    nebula.material.uniforms.uTime.value = elapsed;
    starMaterial.uniforms.uTime.value = elapsed;
    earth.rotation.y += .00055;
    clouds.rotation.y += .00068;
    moon.rotation.y += .00025;
    earthGroup.rotation.y += pointerX * .00008;
    camera.position.x += (pointerX * .32 - camera.position.x) * .018;
    camera.position.y += (-pointerY * .18 - camera.position.y) * .018;
    earthGroup.position.y = .05 + Math.sin(elapsed * .22) * .045;
    renderer.render(scene, camera);
    raf = requestAnimationFrame(render);
  };
  const syncAnimation = () => {
    if (active() && !reducedMotion && !raf) raf = requestAnimationFrame(render);
    else if ((!active() || reducedMotion) && raf) { cancelAnimationFrame(raf); raf = 0; renderer.render(scene, camera); }
  };
  const classObserver = new MutationObserver(syncAnimation);
  classObserver.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  document.addEventListener("visibilitychange", syncAnimation);
  window.addEventListener("resize", resize);

  canvas.addEventListener("pointermove", event => {
    const rect = canvas.getBoundingClientRect();
    pointerX = ((event.clientX - rect.left) / rect.width - .5) * 2;
    pointerY = ((event.clientY - rect.top) / rect.height - .5) * 2;
    if (dragStart) {
      earthGroup.rotation.y = dragStart.rotationY + (event.clientX - dragStart.x) * .003;
      earthGroup.rotation.x = dragStart.rotationX + (event.clientY - dragStart.y) * .002;
    }
  });
  canvas.addEventListener("pointerdown", event => {
    dragStart = { x: event.clientX, y: event.clientY, rotationY: earthGroup.rotation.y, rotationX: earthGroup.rotation.x };
    canvas.setPointerCapture?.(event.pointerId);
  });
  const endDrag = () => { dragStart = null; };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
  window.addEventListener("astra:scene-toggle", () => {
    if (reducedMotion) return;
    paused = !paused;
    updateButton();
    syncAnimation();
  });
  updateButton();
  syncAnimation();
})();