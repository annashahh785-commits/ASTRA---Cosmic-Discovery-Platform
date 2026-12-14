(() => {
  const canvas = document.getElementById("astra-cosmos-canvas");
  if (!canvas || !window.THREE) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  } catch (error) {
    canvas.style.display = "none";
    return;
  }

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
  camera.position.set(0, 0, 17);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
  renderer.setClearColor(0x020713, 0);

  const ambient = new THREE.AmbientLight(0x789ac2, 1.15);
  scene.add(ambient);
  const keyLight = new THREE.PointLight(0x7dbde9, 110, 55);
  keyLight.position.set(7, 5, 5);
  scene.add(keyLight);
  const rimLight = new THREE.PointLight(0x244f9b, 85, 45);
  rimLight.position.set(2, -5, -2);
  scene.add(rimLight);

  const planetGroup = new THREE.Group();
  planetGroup.position.set(7.5, 0.1, -5.8);
  scene.add(planetGroup);

  const planetGeometry = new THREE.SphereGeometry(4.45, 96, 96);
  const planetMaterial = new THREE.MeshPhysicalMaterial({
    color: 0x173b63, roughness: 0.86, metalness: 0.08,
    clearcoat: 0.12, clearcoatRoughness: 0.9
  });
  const planet = new THREE.Mesh(planetGeometry, planetMaterial);
  planetGroup.add(planet);

  const atmosphere = new THREE.Mesh(
    new THREE.SphereGeometry(4.58, 72, 72),
    new THREE.MeshBasicMaterial({ color: 0x4b9bd4, transparent: true, opacity: 0.085, side: THREE.BackSide })
  );
  planetGroup.add(atmosphere);

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(5.1, 7.15, 128),
    new THREE.MeshBasicMaterial({ color: 0x75a9d2, transparent: true, opacity: 0.12, side: THREE.DoubleSide })
  );
  ring.rotation.set(1.18, 0.22, -0.2);
  planetGroup.add(ring);

  const starCount = 2200;
  const starPositions = new Float32Array(starCount * 3);
  const starSizes = new Float32Array(starCount);
  for (let i = 0; i < starCount; i++) {
    const radius = 18 + Math.random() * 65;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    starPositions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
    starPositions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta);
    starPositions[i * 3 + 2] = radius * Math.cos(phi) - 16;
    starSizes[i] = Math.random();
  }
  const starGeometry = new THREE.BufferGeometry();
  starGeometry.setAttribute("position", new THREE.BufferAttribute(starPositions, 3));
  starGeometry.setAttribute("aSize", new THREE.BufferAttribute(starSizes, 1));
  const starMaterial = new THREE.PointsMaterial({ color: 0xb8d9f4, size: 0.055, transparent: true, opacity: 0.72, sizeAttenuation: true });
  const stars = new THREE.Points(starGeometry, starMaterial);
  scene.add(stars);

  const resize = () => {
    const width = Math.max(1, canvas.clientWidth);
    const height = Math.max(1, canvas.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.position.x = width < 700 ? -1.4 : 0;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();

  let frame = 0;
  const render = () => {
    if (!document.hidden && !reducedMotion) {
      planet.rotation.y += 0.00075;
      ring.rotation.z += 0.00008;
      stars.rotation.y += 0.000025;
      frame += 0.002;
      camera.position.y = Math.sin(frame) * 0.08;
      camera.lookAt(0, 0, 0);
    }
    renderer.render(scene, camera);
    if (!reducedMotion) requestAnimationFrame(render);
  };
  render();
})();
