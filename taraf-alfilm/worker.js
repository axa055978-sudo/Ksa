// ============================================================
// طرف الفيلم — Cloudflare Worker (backend)
// ------------------------------------------------------------
// AI (Google Gemini) identifies the movie/series from a scene
// description in any Arabic dialect or English, then TMDB
// enriches it with poster, rating, genre and streaming info.
//
// Secrets needed (set in Cloudflare dashboard → Settings → Variables):
//   GEMINI_KEY  — Google AI Studio API key (free)
//   TMDB_KEY    — TMDB API key (free)
// ============================================================

const TMDB_BASE = "https://api.themoviedb.org/3";
const GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent";

// TMDB genre id → Arabic name (movies + tv)
const GENRES = {
  28:"أكشن", 12:"مغامرة", 16:"أنيميشن", 35:"كوميدي", 80:"جريمة", 99:"وثائقي",
  18:"دراما", 10751:"عائلي", 14:"فانتازيا", 36:"تاريخي", 27:"رعب", 10402:"موسيقى",
  9648:"غموض", 10749:"رومانسي", 878:"خيال علمي", 53:"إثارة", 10752:"حرب", 37:"غربي",
  10759:"أكشن", 10762:"أطفال", 10763:"أخبار", 10764:"واقعي", 10765:"خيال علمي",
  10766:"دراما", 10767:"حواري", 10768:"حرب وسياسة"
};

// TMDB streaming provider name → local platform key used by the site
const PROVIDER_KEY = {
  "Netflix":"netflix", "Shahid":"shahid", "Shahid VIP":"shahid",
  "Amazon Prime Video":"prime", "Amazon Video":"prime",
  "Disney Plus":"disney", "OSN+":"osn", "OSN":"osn",
  "starzplay":"starz", "STARZ":"starz", "Starzplay":"starz"
};

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") return new Response(null, { headers: CORS });

    const url = new URL(request.url);
    const q = (url.searchParams.get("q") || "").trim();
    if (!q) return json({ results: [] });

    try {
      // 1) AI identifies candidate titles from the description
      const candidates = await identifyWithAI(q, env.GEMINI_KEY);

      // 2) Enrich each candidate from TMDB (poster, rating, where to watch)
      const results = [];
      for (const c of candidates.slice(0, 6)) {
        const hit = await enrichFromTMDB(c, env.TMDB_KEY);
        if (hit) results.push(hit);
      }
      return json({ results });
    } catch (err) {
      // Never 500 — frontend falls back to its local database
      return json({ results: [], error: String(err) });
    }
  },
};

function json(obj) {
  return new Response(JSON.stringify(obj), {
    headers: { "Content-Type": "application/json", ...CORS },
  });
}

// ---- Step 1: AI identification --------------------------------
async function identifyWithAI(description, key) {
  const prompt =
`أنت خبير أفلام ومسلسلات عالمي. المستخدم يصف مشهد أو تفاصيل من فيلم أو مسلسل باللهجة العامية (سعودية، مصرية، خليجية) أو بالإنجليزية. خمّن اسم العمل.

الوصف: "${description}"

أرجع فقط JSON array فيه أفضل 5 احتمالات مرتبة من الأعلى ثقة للأقل، بالضبط بهذا الشكل وبدون أي نص إضافي:
[{"title":"English Title","year":2020,"type":"movie","confidence":95}]

- title: الاسم بالإنجليزية كما هو مسجّل عالمياً.
- type: "movie" أو "tv".
- confidence: رقم 0-100.
إذا ما عرفت نهائياً، أرجع [].`;

  const res = await fetch(`${GEMINI_URL}?key=${key}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      contents: [{ parts: [{ text: prompt }] }],
      generationConfig: { temperature: 0.3, responseMimeType: "application/json" },
    }),
  });

  const data = await res.json();
  const text = data?.candidates?.[0]?.content?.parts?.[0]?.text || "[]";
  try {
    return JSON.parse(text);
  } catch {
    const m = text.match(/\[[\s\S]*\]/);  // salvage array if wrapped in prose
    return m ? JSON.parse(m[0]) : [];
  }
}

// ---- Step 2: TMDB enrichment ----------------------------------
async function enrichFromTMDB(candidate, key) {
  const type = candidate.type === "tv" ? "tv" : "movie";
  const query = encodeURIComponent(candidate.title || "");
  if (!query) return null;

  const yearParam = candidate.year
    ? (type === "tv" ? `&first_air_date_year=${candidate.year}` : `&year=${candidate.year}`)
    : "";
  const searchUrl = `${TMDB_BASE}/search/${type}?api_key=${key}&query=${query}&language=ar-SA${yearParam}`;

  const res = await fetch(searchUrl);
  const data = await res.json();
  const hit = data?.results?.[0];
  if (!hit) return null;

  // Where to watch — prefer Saudi region, fall back to US. Map to local keys.
  let platforms = [];
  try {
    const provRes = await fetch(`${TMDB_BASE}/${type}/${hit.id}/watch/providers?api_key=${key}`);
    const provData = await provRes.json();
    const region = provData?.results?.SA || provData?.results?.US;
    if (region?.flatrate) {
      platforms = region.flatrate
        .map(p => PROVIDER_KEY[p.provider_name])
        .filter((k, i, a) => k && a.indexOf(k) === i);  // known + unique
    }
  } catch { /* streaming info optional */ }

  return {
    titleEn:    hit.original_title || hit.original_name || candidate.title,
    titleAr:    hit.title || hit.name || candidate.title,
    year:       (hit.release_date || hit.first_air_date || "").slice(0, 4) || String(candidate.year || ""),
    rating:     hit.vote_average ? Number(hit.vote_average.toFixed(1)) : null,
    posterPath: hit.poster_path || null,              // same /abc.jpg convention as the site
    genres:     (hit.genre_ids || []).map(id => GENRES[id]).filter((g, i, a) => g && a.indexOf(g) === i).slice(0, 3),
    overview:   hit.overview || "",
    type:       type === "tv" ? "series" : "movie",
    platforms,
    confidence: candidate.confidence ?? null,
  };
}
