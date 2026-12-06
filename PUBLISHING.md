# Publishing straits.ai OSINT Exposure Desk

Three ways to ship the same build (`npm run build` writes `dist/public`).

## 1. Web app

`dist/public` is a static site with hash routing, so any static host works: Perplexity publishing, Vercel, Netlify, S3 + CloudFront, or an agency web server. The Treasury desk is at `#/treasury/scenario`.

## 2. Installable mobile web app (no store)

The build includes a web app manifest, home-screen icons and an offline cache (`sw.js`). On iPhone: open the site in Safari, tap Share, then Add to Home Screen. On Android: Chrome menu, then Install app. It opens full screen with its own icon. Needs HTTPS.

## 3. Apple App Store (iOS)

The native shell is a Capacitor project in `ios/`. It packages `dist/public` into a native iOS app.

What you need, which only you can set up:
1. Apple Developer Program membership: 99 USD a year; government entities can request a fee waiver (developer.apple.com/programs/enroll).
2. An app record in App Store Connect with a bundle ID. Change `appId` in `capacitor.config.ts` to match it.
3. An App Store Connect API key (Users and Access > Integrations): key ID, issuer ID and the .p8 file.
4. A Mac with Xcode, or the included GitHub Actions workflow on a GitHub-hosted Mac.

Build and upload:
- On a Mac: `npm ci && npm run build && npx cap sync ios && npx cap open ios`, then in Xcode choose Product > Archive > Distribute App > App Store Connect.
- Without a Mac: push this repo to GitHub, add the four secrets listed at the top of `.github/workflows/ios-testflight.yml`, then run "iOS to TestFlight" from the Actions tab. The build appears in TestFlight in App Store Connect; submit it for review from there.

App Review risk to plan for: guideline 4.2 (Minimum Functionality) says an app should "elevate it beyond a repackaged website". Before submitting, add native value such as tripwire push notifications, the iOS share sheet for briefs, and offline holdings import from Files. The Capacitor plugins @capacitor/push-notifications, @capacitor/share and @capacitor/filesystem cover these.

Capacitor 9 needs Node 24 or newer.

## Government use

For federal buyers, plan the hosting path separately: FedRAMP authorization for a cloud-hosted version, or delivery as a static bundle into an agency-run environment.
