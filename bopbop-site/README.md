# Bopbop – Focus Timer (website version)

A static web app: no build step, no server code. Everything is in this folder.

```
index.html            the app
manifest.webmanifest  lets people "Add to Home Screen" as an app
sw.js                 service worker (offline use, audio caching)
icons/                app icons
audio/                ambient loops, chimes and meditation music
```

## Try it on your computer
```
cd bopbop-site
python3 -m http.server 8080
```
Open http://localhost:8080. (Opening index.html by double-clicking works for the app,
but sounds and the service worker need a local server.)

## Put it on GitHub
1. Create a new empty repository on github.com (for example `bopbop`).
2. In this folder:
```
git init
git add .
git commit -m "Bopbop website"
git branch -M main
git remote add origin https://github.com/YOUR-NAME/bopbop.git
git push -u origin main
```
(You can also drag the folder's contents into the repository page on github.com.)

## Deploy (pick one, all are free to start)
**GitHub Pages:** repository → Settings → Pages → "Deploy from a branch" → `main` / `/ (root)`.
Your site appears at https://YOUR-NAME.github.io/bopbop/.

**Vercel:** vercel.com → Add New → Project → import the repository. Framework: "Other".
Leave build command and output directory empty. Every push to `main` redeploys.

**Netlify / Cloudflare Pages:** connect the repository, leave the build command empty and
publish directory as `/` (or `.`).

Vercel, Netlify and Cloudflare also read the cache settings in `vercel.json` / `_headers`.

## Releasing an update
1. Change the files and push to `main`.
2. Open `sw.js` and bump `VERSION` (for example `bopbop-v2`) so installed copies refresh.

## Install on a phone
Open the live site in Safari (iPhone) or Chrome (Android) → Share/menu → Add to Home Screen.
Sound, offline use and the home-screen icon work from there. Vibration works on Android
only; iPhone vibration and Apple Watch need the native app (next step).

## Before real customers
- `PW.demo` in `index.html` is still `true`: the paywall simulates purchases and the
  prices are placeholders. Connect real billing before charging anyone.
- Add a privacy policy page; the stores and payment providers will ask for its link.
