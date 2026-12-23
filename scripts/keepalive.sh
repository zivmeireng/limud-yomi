#!/usr/bin/env bash
# כמה שאילתות קריאה למסד, כדי ש-Supabase לא ישהה את הפרויקט החינמי בגלל חוסר שימוש.
# הכתובת והמפתח הציבורי נקראים מ-index.html, כך שיש להם מקור אחד.
set -euo pipefail
cd "$(dirname "$0")/.."

url=$(sed -n "s/^const SB_URL = '\(.*\)';.*/\1/p" index.html)
key=$(sed -n "s/^const SB_KEY = '\(.*\)';.*/\1/p" index.html)
[[ -n $url && -n $key ]] || { echo "SB_URL/SB_KEY not found in index.html" >&2; exit 1; }

for path in \
  'tracks?select=id,session_count' \
  'sessions?select=seq,title&track=eq.mb&order=seq&limit=1' \
  'sessions?select=seq,title&track=eq.kz&order=seq&limit=1' \
  'sessions?select=seq,title&track=eq.mb&order=seq.desc&limit=1' \
  'sessions?select=seq,title&track=eq.kz&order=seq.desc&limit=1'
do
  body=$(curl -fsS --max-time 30 --retry 4 --retry-all-errors -H "apikey: $key" "$url/rest/v1/$path")
  # תשובה ריקה פירושה שהמסד לא החזיר תוכן: להיכשל כדי ש-GitHub ישלח התראה
  jq -e 'type == "array" and length > 0' <<<"$body" >/dev/null || { echo "Unexpected response for $path: $body" >&2; exit 1; }
  echo "ok: $path"
done
