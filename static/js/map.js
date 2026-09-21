function renderMap(amenities) {
  const map = L.map("map").setView([46.8, 8.2], 8);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(map);

  amenities.forEach((amenity) => {
    const [longitude, latitude] = amenity.geometry.coordinates;
    const name = amenity.properties?.name || "Drinking-water point";
    L.marker([latitude, longitude]).addTo(map).bindPopup(name);
  });
}
