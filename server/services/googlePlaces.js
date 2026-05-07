const BASE = 'https://maps.googleapis.com/maps/api/place';

export async function findPlaces({ industry, city, limit = 20, apiKey }) {
  const query = encodeURIComponent(`${industry} in ${city} TX`);
  let token = null; const results = [];
  while (results.length < Math.min(limit, 60)) {
    const url = token
      ? `${BASE}/textsearch/json?pagetoken=${token}&key=${apiKey}`
      : `${BASE}/textsearch/json?query=${query}&key=${apiKey}`;
    const res = await fetch(url); const data = await res.json();
    for (const p of data.results || []) {
      results.push(await placeDetails(p.place_id, apiKey));
      if (results.length >= Math.min(limit, 60)) break;
    }
    token = data.next_page_token;
    if (!token) break;
    await new Promise(r => setTimeout(r, 2000));
  }
  return results;
}

async function placeDetails(placeId, apiKey) {
  const fields = 'name,formatted_address,formatted_phone_number,website,rating,user_ratings_total,opening_hours,business_status,place_id';
  const res = await fetch(`${BASE}/details/json?place_id=${placeId}&fields=${fields}&key=${apiKey}`);
  const { result } = await res.json();
  return {
    place_id: result.place_id,
    business_name: result.name,
    address: result.formatted_address,
    phone: result.formatted_phone_number || '',
    website: result.website || '',
    rating: result.rating || null,
    user_ratings_total: result.user_ratings_total || 0,
    hours_status: (result.opening_hours?.weekday_text || []).join(' ').includes('Open 24 hours') ? 'Open 24/7' : 'Limited Hours',
    business_status: result.business_status || ''
  };
}
