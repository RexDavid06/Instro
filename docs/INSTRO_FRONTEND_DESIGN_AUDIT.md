# Instro Frontend Design Audit

**Scope:** Source-based audit of the React/Vite frontend in `frontend/src` and its Tailwind configuration. This report reflects implemented code, not assumed product functionality. No application files were changed. The only requested deliverable is this document.

**Inspection limitation:** Layout behavior below is read from CSS breakpoints and component structure. No live browser/device session or seeded production dataset was available, so actual rendered appearance, overflow at exact viewport widths, and populated/empty API behavior could not be visually confirmed.

## Executive assessment

Instro has a coherent editorial-tech direction: warm off-white surfaces, near-black type, acid-lime accents, Manrope display typography, compact uppercase labels, and simple geometric music motifs. The landing page clearly states the instrumentalist focus and describes a discover → watch → request journey. The strongest product-specific ideas are the instrument-first filters, profile performance demo, role-aware dashboard, and booking request details.

The main risks to perceived polish and trust are the abstract hero artwork where a real musician/performance image could establish credibility, the very small type used throughout dense operational views, limited trust signals in profiles and booking, and incomplete product finishing details (for example, the literal `.example` support email and missing visible sign-in recovery affordance). Public profile video and booking are distinct in code but their mobile and failure behavior is not fully represented with explicit user-facing states. The overall experience is credible and distinctive in palette, but still reads as an early marketplace rather than a mature booking product.

## 1. Brand and visual identity

### Palette

The authored core tokens are defined in `frontend/src/styles.css` and duplicated in `frontend/tailwind.config.js`:

| Role | HEX | Source use |
|---|---|---|
| Ink | `#121411` | Main brand dark, primary button, text |
| Paper | `#F5F5F0` | Page and navigation background |
| Lime | `#C5F55D` | Brand mark, primary accent, CTA |
| Muted text | `#74766F` | Secondary copy |
| Hairline | `#DEDFD8` | Dividers and borders |
| White | `#FFFFFF` | Cards and form surfaces |
| Body text | `#171914` | Root foreground |

Additional recurring colors include charcoal `#171914` (footer), soft sage `#DFE3D1` (landing art), pale sage `#E8EADF` / `#E7EBDC` (support panels), accent green `#7E9F33` and `#86A835` (emphasis), and neutral border `#E5E6DF`. Status colors are semantic: pending `#F6EED7` / `#8D6D15`, accepted `#E5F0D5` / `#537529`, declined/cancelled `#F4E4E0` / `#9A4F40`, completed `#E9EAE6` / `#65675F`. Many one-off neutral and green shades are authored in CSS; use the token palette above for promotional work and reserve the extras for UI states.

### Type and logo

- **Body/UI:** `DM Sans`, sans-serif, declared on `:root` and Tailwind `fontFamily.sans`.
- **Display/brand:** `Manrope`, sans-serif, used for the wordmark, headlines, and key metrics; Tailwind `fontFamily.display` is Manrope.
- `frontend/index.html` should be checked for font loading when producing final collateral. In the inspected source there are no local font assets; if remote font loading is absent, browser fallback is possible. The CSS references font families but does not itself load them.
- Wordmark is text `INSTRO` in bold Manrope with a terminal lime dot. A lime circular mark holds a Lucide `Music2` icon. It appears at the left of the desktop header, footer, and authentication art/mobile auth header. There is no standalone image logo asset in the frontend.

### Visual language

- Warm light canvas with dark footer/auth feature panel, restrained green-lime accents.
- Typography uses oversized, tight-tracked display headings; tiny letter-spaced uppercase eyebrow labels; quiet secondary copy.
- Buttons are compact, mostly 4–5 px radius: dark filled, outlined neutral, or lime filled. Hover lifts buttons by 2 px.
- Cards use white backgrounds, thin gray borders, minimal shadowing (generally none), and square-to-subtle-radius corners. Borders and spacing do most of the grouping.
- The landing illustration is CSS-built geometry: pale sage rectangular panel, fine grid, orbit rings, lime disc, music glyphs, and small caption card. Auth uses a dark panel and orbit rings. Elsewhere, instrument imagery is user-uploaded photos and video; the interface uses Lucide icons for utility and `Music2` fallbacks.
- Personality: focused, modern, calm, slightly editorial and product-led. Lime provides energy without the high-saturation visual language of a concert flyer. The positioning is a niche marketplace for instrumental performance, not a general entertainment directory.

## 2. Routes and page audit

`frontend/src/App.tsx` defines these routes. Unknown paths redirect to `/`. The app shows an `INSTRO.` full-screen loader while checking an existing token; protected routes redirect anonymous visitors to `/login`, and role-restricted routes redirect the wrong role to `/dashboard`.

| Route | Access | Purpose and implemented content |
|---|---|---|
| `/` | Public | Landing page: instrumentalist-focused hero, dual CTA, abstract geometric art, instrument strip, featured musicians or launch fallback, 3-step process, musician CTA, value propositions, final discovery CTA. Featured cards have photo/avatar fallback, primary instrument, experience, city/country, bio excerpt, other instrument tags, profile and booking links. Featured request has skeleton cards while loading; empty data has a launch panel. |
| `/discover` | Public | Musician discovery. Heading, search text, instrument select, city input, result count, experience filter, sort select, musician card grid, load-more pagination, loading skeletons, API error banner, and no-results empty state. Search is instrument-, location-, experience-, and sort-aware in request parameters. |
| `/musicians/:id` | Public | Musician profile. Back link, photo or music-icon avatar, name, primary instrument, location, experience, booking CTA, biography, instrument list with primary badge, performance video player or explicit “Performance video not available” state, and profile facts (location, years, account date). Loading uses a gray placeholder; failure/absence shows an unavailable state and browse CTA. |
| `/about` | Public | About/purpose page. Intro heading and description, purpose panel with music icon and explanatory copy, then three value statements: play is the point, show rather than tell, direct connection. |
| `/contact` | Public | Contact page. Intro and email panel linking to `hello@instro.example`. The page visibly notes that this address must be updated before launch, which is a concrete release-readiness issue. |
| `/login` | Public when logged out | Auth split layout with dark brand panel and geometric orbit illustration, form-side welcome copy, email/password fields, password visibility toggle, validation/API error banner, submit busy label, and link to registration. Logged-in users go to dashboard. No password-reset link is implemented in the inspected component. |
| `/register` | Public when logged out | Same auth layout. Adds role selector (client / instrumentalist), name, email, username, password, and CTA. Role can be preselected by `?role=musician` or `?role=client`; success takes the user to dashboard. Logged-in users go to dashboard. |
| `/dashboard` | Authenticated (both roles) | Role-aware welcome and CTA, optional musician profile completion nudge, four booking stats, recent booking activity, and a musician profile preview or client discovery prompt. Recent activity has a loading line and role-specific empty state. |
| `/bookings` | Authenticated | Booking management heading, tabs (`All bookings`, `Pending`, `Accepted`, `Completed`) with counts, booking rows and role-aware controls; loading line and status-specific empty states. |
| `/bookings/:id` | Authenticated | Booking details: event, request date/status, event type/date/time/location, other party, notes; musician can accept/decline pending requests; client can cancel pending/accepted requests. Loading line, not-found state and error banner are present. |
| `/profile/edit` | Authenticated musician only | Professional profile editor organized into essentials, instruments, and story; upload/update photo; performance demo upload; profile status and public preview. Includes save feedback, errors, upload progress, file constraints, and loading state. |
| `/settings` | Authenticated | Account display name, read-only email and account type, save feedback, session/sign-out panel. |

### Shared navigation and content patterns

The header contains the logo, “Find musicians,” “About,” and either logged-out “Log in” / “Get started” or logged-in Dashboard / Bookings / Settings / display-name sign-out. The footer includes logo, “Discover. Connect. Book.”, About, Contact, Discover musicians, and copyright. Active styling is only explicitly set for the exact `/discover` pathname. Auth-only routes remain reachable through this shared header after login. There is no client/musician-specific primary navigation distinction beyond dashboard content and guards.

## 3. User experience assessment

### Navigation and purpose

The landing headline, “THE HOME FOR INSTRUMENTALISTS” eyebrow, and plain supporting sentence make the niche and core value legible. Clients get a direct “Find a musician” path; musicians get “Join as a musician.” The how-it-works sequence is simple and maps to actual browse, profile/video, and booking functions. The header is short and familiar. The footer offers a secondary route to contact.

A limitation is that the two audiences share much of the same public framing; client booking and musician earning/profile benefits could be differentiated more clearly in the first screen. Header active-state feedback does not extend to About or other routes. Booking and musician profile flows are not represented in navigation with contextual breadcrumbs beyond simple back links.

### Discovery and profile

Discovery has a strong functional foundation: searchable musicians, primary-instrument filtering, city, experience thresholds, sorting, visible count, cards and pagination. The card structure offers quick comparison without opening each profile. Profile facts are useful and the video is correctly elevated as a core proof point.

The source does not implement availability, pricing, genre/style facets beyond free-text search, ratings/reviews, verification, response time, or location radius. The audit does not assume those exist. There is no visible client-facing way to judge booking fit beyond listed profile facts and performance clip. Video has native controls and no custom poster/art direction evident in component source. It uses `preload="none"`, which is considerate of page load.

### Booking and role journeys

- **Client:** landing/discover → musician profile → booking request modal → request form → “request sent” state → dashboard/bookings to track it. A logged-out client sees account creation/login choices in the modal. Role guard protects musician-only editing.
- **Musician:** register with musician role → dashboard → profile completion nudge → profile editor → public profile becomes discoverable → requests appear in bookings/dashboard → accept/decline from booking row/detail.
- Booking form captures client name, event name/type/date/time/location and optional details. Submission has busy, error, and success states. Detail view exposes status actions.

The form is structured and clear but asks for several operational details in a modal, which can feel long on a phone. No explicit booking price, availability calendar, payment, messaging thread, or confirmation workflow beyond status actions is present in frontend code; avoid implying those in promotional copy. Account sign-in is required for submitting. The musician-facing decision and client cancellation are clear, though no confirmation dialog is visible in inspected source.

### Trust, accessibility, polish

Professional trust is supported by a profile photo, years of experience, demo video, event-specific booking details and a legible status system. However, source shows no review/verification UI, no pricing/availability, and no visible privacy/security reassurance near account or booking submission. No alt text strategy is visible for CSS background profile photos, and icon-only controls rely on aria-label inconsistently (mobile menu and password visibility do have labels). Focus treatment is defined for some form fields; keyboard, contrast, and screen-reader behavior were not browser-tested. Many small labels and paragraph sizes are around 8–11 px, which is visually delicate and likely too small for comfortable reading, especially on mobile.

## 4. Responsive design (source inspection)

The stylesheet uses breakpoints at `max-width:1250px`, `850px`, and `650px`, plus a reduced-motion media query.

- **Desktop (>850 px):** landing hero is a two-column copy/art composition; cards, profile, dashboard, editor and auth use multi-column grids. Header links are horizontal. Auth uses a dark illustration panel next to the form.
- **Tablet (≤850 px):** hero gap/art dimensions and heading size reduce; instrument strip tightens; process section becomes stacked with a two-column intro; Why section becomes one column; auth columns narrow; edit columns compress. There is no separate tablet navigation pattern; hamburger only appears at 650 px and below.
- **Mobile (≤650 px):** header reduces to 65 px and a hamburger toggles a full-width vertical dropdown below the header. Landing stacks hero copy/art, cards and value sections; instrument strip wraps and horizontally scrolls its instrument names; search panel becomes two columns with search full-width; musician cards, profile columns, dashboard panels, and editor become single-column; auth art is hidden and a small logo is shown; booking modal form collapses to one column; footer becomes two columns.

Positive: broad layouts have explicit mobile treatments, navigation is reduced, cards stack, and reduced-motion preferences are honored. Risks to validate in a real browser: the instrument strip intentionally scrolls horizontally; the bookings tab strip also scrolls; small metadata and controls may be cramped; booking rows and filter controls have narrow widths; the modal has a 95vh max-height and internal scrolling. No systematic overflow or touch-target verification was possible from source alone. The mobile interface is thoughtfully reflowed but its dense operational screens and small typography keep it from feeling fully phone-polished without a real device pass.

## 5. Design assessment

### Preserve

1. The distinct ink / paper / lime palette and disciplined use of lime for calls to action.
2. The clear instrumentalist-specific language and two audience entry points.
3. The discover → performance demo → booking sequence and its visual hierarchy.
4. The profile card’s useful at-a-glance facts and dedicated demo-video section.
5. The modular, low-decoration component system, restrained borders, and responsive single-column fallbacks.

### Generic or unfinished

- Geometric orbit/music-note art is attractive and consistent, but abstract and reusable; it does not show a musician, instrument, or real performance. Some generic product claims (e.g., “right sound”) could belong to many music services.
- Profile and marketplace trust relies on self-entered data; no verification or social proof UI is present in the inspected frontend.
- Contact email is a placeholder and explicitly marked for replacement.
- Font references exist, but no local font assets were found; delivery depends on external font-loading setup in `index.html` or fallback behavior.
- Form and booking interfaces use very small text, and visual hierarchy in the private product is less editorial than the landing page.

### Professional scorecard

- **Trust:** Moderate. Useful profile fields and video help, but no review/verification/availability/pricing signals are visible; placeholder contact email undercuts readiness.
- **Professionalism:** Good visual consistency, moderate operational polish. Clear spacing and stable UI language; smaller labels and unresolved launch details reduce confidence.
- **Creativity:** Moderate to strong. The lime-on-sage geometric identity is recognizable, though actual musician imagery would make it more ownable.
- **Musical identity:** Strong in copy and icon motifs, moderate in visuals. It clearly says instrumentalists but the landing illustration does not depict instrumental playing.

### Five premium improvements

1. **Make the hero unmistakably about performance:** pair the existing geometric frame with a carefully art-directed, real musician-in-performance image or a cropped silent demo still; keep the sage/lime motif as a framing device.
2. **Raise typographic comfort:** set a deliberate minimum for body copy, metadata, and controls (especially 8–11 px labels), then retune dense mobile layouts so essential information remains readable without shrinking.
3. **Add evidence-led trust where the current product supports it:** prioritize the profile photo, clear demo thumbnail/player, instrument and experience hierarchy, and complete contact details. Only add verification, reviews, availability, or pricing if product/backend support is implemented.
4. **Polish the booking path:** visually group event logistics into scannable steps or sections, keep submission status persistent/clear, and ensure the mobile modal action and close controls remain easy to reach. Retain the actual current form fields and avoid suggesting payment or instant confirmation.
5. **Unify private-screen finish:** align dashboards, booking lists, profile editor, and settings more closely with the landing page’s generous typography and accent hierarchy; refine status contrast, icon consistency, and keyboard/focus visibility. Replace the contact placeholder and ensure fonts load reliably before launch.

## 6. E-flyer creative brief (Canva-ready)

### Objective and audience

Promote Instro as a focused technology platform connecting people who need instrumentalists with instrumentalists available for booking. Speak to both clients planning an event and instrumentalists seeking professional discovery. The creative must read as a premium marketplace/product advertisement, not an event announcement or concert bill.

### Brand palette

Use these exact site colors as the flyer foundation:

- Ink: **`#121411`**
- Paper: **`#F5F5F0`**
- Lime: **`#C5F55D`**
- Muted text: **`#74766F`**
- Hairline: **`#DEDFD8`**
- White: **`#FFFFFF`**
- Supporting sage from the existing hero artwork: **`#DFE3D1`**

Recommended ratio: paper 55–65%, ink 20–30%, lime 8–12%, sage as a quiet supporting field. Reserve lime for the logo mark, a short headline emphasis, instrument detail, and CTA. Keep small text ink or high-contrast muted gray.

### Typography

Use **Manrope ExtraBold/Bold** for Instro wordmark and headline; use **DM Sans Medium/Regular** for supporting copy, labels, and CTA. The website uses tight, oversized display typography and small letter-spaced uppercase eyebrows; reproduce those traits while keeping flyer body copy comfortably legible. If unavailable in Canva, choose the closest clean geometric sans alternatives and use one display family plus one supporting family consistently. Do not introduce script, distressed, or novelty display fonts.

### Visual style and imagery

A clean, spacious, editorial technology advertisement with a clear product hierarchy. Use a warm paper field and one deep ink block or panel, lime accent geometry, thin sage grid/orbit lines, and restrained rounded rectangles. Add one authentic, premium photograph of an instrumentalist actively playing (hands/instrument visible, performer context clear, uncluttered background). Prefer a close performance crop that feels candid and professional rather than a staged band lineup. The photo should show an instrument unmistakably and should not center a vocalist, DJ, generic crowd, stage lights, or concert audience. If no licensed photo is available, use a tasteful instrument close-up with the same CSS-inspired orbit/grid motif; do not use stock concert-poster collage. A small UI-inspired profile/video card can reinforce the product, but keep it generic and avoid fabricating ratings, counts, price, or features.

### Recommended composition

1. **Top bar:** Instro wordmark at upper left, optionally a small “FOR CLIENTS + INSTRUMENTALISTS” eyebrow at upper right.
2. **Primary message:** large left-aligned headline in ink, with one phrase in lime; short two-line supporting copy underneath.
3. **Hero visual:** right half (or lower-right on mobile) contains a single musician-performance photo inside a restrained sage frame, overlaid with one lime circle/orbit detail and a small “performance demo” UI cue.
4. **Simple journey strip:** three compact labels with minimal line icons: **Discover → Watch → Request a booking**. Do not imply payment, guaranteed availability, or instant booking.
5. **CTA block:** high-contrast lime button-like rectangle with the action and actual website URL/QR code. Link destination should be verified before publishing; the inspected source does not identify a production domain.
6. **Footer:** “Discover. Connect. Book.” and small logo; avoid excess legal/feature text.

Use large margins and a clear alignment grid. Keep the text area to roughly 35–45% of the composition and one focal image. Do not add event date, venue, ticket price, artist lineup, or concert language.

### Flyer copy

**Headline:** Find the right musician for your next performance.

**Supporting copy:** Discover instrumentalists, watch their performance demos, and send a booking request for your event. Musicians can build a professional profile and get discovered by people looking to book.

**Journey labels:** Discover musicians · Watch them play · Request a booking

**Primary CTA:** Find a musician

**Secondary CTA (optional):** Join as an instrumentalist

**Brand sign-off:** Instro — Discover. Connect. Book.

Keep the exact “request a booking” phrasing. Avoid claims such as “instant booking,” “verified,” “top-rated,” “available now,” or guarantees because the inspected frontend does not substantiate them.

### Dimensions and export

- **Instagram portrait feed:** 1080 × 1350 px (4:5), recommended primary version.
- **Instagram square feed:** 1080 × 1080 px (1:1), optional crop/alternate.
- **Instagram Story / Reels cover / WhatsApp Status:** 1080 × 1920 px (9:16); keep headline and CTA in the central safe area away from top/bottom interface overlays.
- **WhatsApp direct sharing:** use the 1080 × 1350 px portrait master for a readable in-chat preview; create a 1080 × 1920 px status variant if needed.
- Export PNG for sharp typography and graphic elements; use optimized high-quality JPG if file-size constraints matter. Confirm CTA URL/QR scan and line breaks on an actual phone before sharing.

### Website consistency checklist

- Use the actual wordmark treatment: Manrope `INSTRO`, lime dot, lime circular `Music2` mark if recreated; do not invent a new logo.
- Match the exact core palette and the paper/ink/lime balance above.
- Use Manrope for display and DM Sans for body; preserve uppercase, letter-spaced eyebrow styling in moderation.
- Keep geometry subtle and secondary to a real instrumentalist/performance image.
- Use the site’s current promise and journey: discover musicians, view profile/demo, request booking; separate musician profile creation from client discovery in the secondary CTA.
- Do not invent app screenshots, URL, testimonials, ratings, user counts, availability, pricing, verification badges, payment, or platform guarantees. Verify real URL and replace the placeholder contact address before including either.

## Concise visual identity summary

Instro is a warm, minimal, product-led instrumentalist marketplace identity: Manrope display headlines and wordmark, DM Sans interface copy, near-black `#121411`, paper `#F5F5F0`, and bright lime `#C5F55D`, supported by sage geometry and fine neutral borders. Its strongest visual signature is the lime circular music mark and disciplined editorial layout. For promotional work, pair that system with authentic instrumental performance imagery and the clear promise: **discover instrumentalists, watch them play, and request a booking.**
