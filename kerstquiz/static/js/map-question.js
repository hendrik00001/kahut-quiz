/* Lazy-loaded Leaflet map for map-guess questions. */
(() => {
  const REGIONS = {
    world: { center: [20, 0], zoom: 2 },
    north_america: { center: [39, -98], zoom: 3 },
    south_america: { center: [-15, -60], zoom: 3 },
    europe: { center: [52, 15], zoom: 4 },
    africa: { center: [0, 20], zoom: 3 },
    asia: { center: [32, 90], zoom: 3 },
    oceania: { center: [-25, 135], zoom: 3 },
  };

  let leafletPromise;
  let currentMap;
  let currentMarker;

  function loadLeaflet() {
    if (window.L) return Promise.resolve(window.L);
    if (leafletPromise) return leafletPromise;

    leafletPromise = new Promise((resolve, reject) => {
      const stylesheet = document.createElement('link');
      stylesheet.rel = 'stylesheet';
      stylesheet.href = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css';
      document.head.append(stylesheet);

      const script = document.createElement('script');
      script.src = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js';
      script.onload = () => resolve(window.L);
      script.onerror = () => reject(new Error('Kaartbibliotheek laden mislukt.'));
      document.head.append(script);
    });
    return leafletPromise;
  }

  window.destroyMapQuestion = function destroyMapQuestion() {
    if (currentMap) currentMap.remove();
    currentMap = null;
    currentMarker = null;
  };

  window.mountMapQuestion = async function mountMapQuestion(
    container,
    region,
    onSelect,
    onStatus,
  ) {
    window.destroyMapQuestion();
    onStatus('Kaart laden…');
    try {
      const L = await loadLeaflet();
      if (!container.isConnected) return;
      const view = REGIONS[region] || REGIONS.world;
      currentMap = L.map(container, {
        scrollWheelZoom: false,
        worldCopyJump: true,
      }).setView(view.center, view.zoom);
      const tiles = L.tileLayer(
        'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
        {
          maxZoom: 19,
          updateWhenIdle: true,
          keepBuffer: 1,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        },
      ).addTo(currentMap);
      tiles.on('tileerror', () => {
        onStatus('Kaarttegels laden niet. Controleer de internetverbinding.');
      });
      currentMap.on('click', (event) => {
        const point = {
          latitude: event.latlng.lat,
          longitude: event.latlng.lng,
        };
        if (currentMarker) currentMarker.remove();
        currentMarker = L.circleMarker(event.latlng, {
          radius: 10,
          color: '#ffffff',
          weight: 3,
          fillColor: '#bd2938',
          fillOpacity: 1,
        }).addTo(currentMap);
        onSelect(point);
        onStatus('Plek gekozen. Tik op Verstuur om je antwoord vast te leggen.');
      });
      requestAnimationFrame(() => currentMap?.invalidateSize());
      onStatus('Tik op de kaart om je gok te plaatsen.');
    } catch (error) {
      onStatus('De kaart kon niet laden. Controleer de internetverbinding.');
    }
  };
})();
