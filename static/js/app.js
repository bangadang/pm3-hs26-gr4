$(async function () {
  const [amenitiesResponse, statsResponse] = await Promise.all([
    fetch("/api/amenities"),
    fetch("/api/stats?group_by=city")
  ]);

  if (!amenitiesResponse.ok || !statsResponse.ok) {
    throw new Error("Unable to load drinking-water data");
  }

  renderMap(await amenitiesResponse.json());
  renderCityChart((await statsResponse.json()).items);
});
