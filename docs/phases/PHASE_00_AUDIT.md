# Phase 00 — Zenex Repository Audit and Preservation Report

## 1. Executive Summary
This audit covers 100% of the tracked files in `https://github.com/SurajPrathipati/Zenex` at commit `47424dc` (`Initial commit - Zenex project setup`).

- **Total files inspected:** 20 (all in repository root, 0 subdirectories, 0 local binary assets)
- **Total lines inspected:** ~1,610 lines across HTML, CSS, and JavaScript
- **Git status:** Clean working tree on branch `main`, synced with `origin/main`
- **Architecture:** Static client-side multi-page prototype (HTML/CSS/vanilla JS)
- **Backend / Database / Auth server / Build tool / Tests:** None present
- **Preservation status:** All 20 original files and `.git` remain completely untouched.

---

## 2. Verified vs. Assumed Statement
- **Verified Findings:** All file inventories, code defects, line counts, embedded content counts, external URLs, and Git metadata reported below were directly inspected from repository files and Git commands.
- **Assumptions / Unverified Externals:** External URL availability/embeddability (YouTube, Canva, Instagram AI Studio, GeeksforGeeks, Tutorialspoint, Coursera, MIT OCW, Khan Academy, OpenStax, NPTEL, jsDelivr CDN) was **not** probed over the network in this offline audit. Target user personas and future module requirements are architectural plans documented in `docs/PROJECT_VISION.md` and `docs/MASTER_ARCHITECTURE.md`.

---

## 3. Complete File Inventory

| File | Bytes | Lines | Role | Linked / Used By | Status |
| --- | ---: | ---: | --- | --- | --- |
| `sign.html` | 6,146 | 186 | Sign In / Sign Up UI using `localStorage` | Entry page (unlinked from others) | Broken security / missing doctype |
| `dash.html` | 2,014 | 67 | Main dashboard navigation hub | Target of `sign.html` redirect | Functional hub, links external chatbot |
| `trail.html` | 1,967 | 67 | Alternate/older copy of dashboard ("trial" typo) | Unlinked | Obsolete duplicate with broken links |
| `index.html` | 1,732 | 48 | Test setup form ("CYOT" / Test Yourself) | Linked by `dash.html`, `trail.html` | Partial; offers missing quiz topics |
| `style.css` | 1,231 | 75 | Styles for `index.html` and `test.html` | `index.html`, `test.html` | Minor unused selectors & no hover change |
| `script.js` | 649 | 16 | Saves test config to `localStorage`, redirects to `test.html` | `index.html` | Partial; unused `#testDetails` flow |
| `test.html` | 609 | 21 | Timed MCQ quiz runner UI | Target of `script.js` redirect | Functional shell |
| `test.js` | 12,771 | 161 | Hardcoded 60-MCQ bank + timer + client-side grading | `test.html` | Multiple bugs & missing topics |
| `tut.html` | 978 | 28 | Branch/topic selector for Tutorials | Linked by `dash.html` | Shell; blocked by `tut.js` bug |
| `tut.css` | 752 | 40 | Styles for `tut.html` | `tut.html` | Clean prototype styling |
| `tut.js` | 896 | 23 | Branch → topic dropdown logic & redirect | `tut.html` | **Broken** (`ReferenceError`) |
| `resources.html` | 1,277 | 33 | Flashcards & video embed viewer | Intended target of `tut.js` | Functional standalone |
| `resources.css` | 848 | 49 | Styles for `resources.html` | `resources.html` | **CSS syntax bug** line 9 |
| `resources.js` | 7,291 | 115 | 36 flashcards + 6 YouTube embeds across 6 topics | `resources.html` | Reusable content; ignores query params |
| `materials.html` | 5,770 | 140 | Self-contained accordion of external study links | Linked by `dash.html` | Functional; inline CSS/JS |
| `materials.css` | 931 | 55 | Duplicate of `materials.html` inline CSS | **None (orphan)** | Unused duplicate |
| `materials.js` | 3,578 | 73 | Duplicate of `materials.html` inline JS | **None (orphan)** | Unused duplicate; wrong DOM ID |
| `progress.html` | 6,678 | 200 | Random mock Chart.js performance dashboard | Linked by `dash.html` | Mock data only + DOM XSS risk |
| `chatbot.html` | 1,936 | 67 | Placeholder AI bot redirecting to Instagram AI Studio | Linked by `trail.html` only | Broken URL concatenation / placeholder |
| `canva_test.html` | 1,033 | 18 | Standalone Canva iframe embed test | **None (orphan)** | Experimental artifact |

---

## 4. Original User Experience & Workflows
1. **Authentication (`sign.html`):** User registers (stored in `localStorage` under username key) → signs in → 2-second loading screen → redirected to `dash.html`.
2. **Dashboard Hub (`dash.html`):** Central menu with 5 cards:
   - **Tutorials** → `tut.html` (select branch & topic) → intended to open `resources.html` (currently broken by `ReferenceError`).
   - **Chatbot** → jumps straight to external Instagram AI Studio URL (bypasses `chatbot.html`).
   - **CYOT** → `index.html` (select topic, difficulty, duration) → `script.js` stores choices in `localStorage` → `test.html` (`test.js` runs countdown timer and grades MCQs client-side).
   - **Progress Report** → `progress.html` (user types name & branch, clicks "Generate Test Records" to render random bar charts via Chart.js).
   - **Materials** → `materials.html` (expand branch → expand topic → open external study links in new tab).

---

## 5. Reusable Components & Valuable Existing Content
Even though the UI and code architecture will be replaced in Zenex 2.0, the following **domain content** is valuable and should be migrated into backend seed scripts:
- **60 MCQ Questions (`test.js`):**
  - `c`: 10 easy, 10 medium, 10 hard (30 questions)
  - `data-structures`: 10 easy, 10 medium, 10 hard (30 questions)
- **36 Flashcards (`resources.js`):**
  - 6 each for `C`, `OS`, `Data Structures`, `DSA`, `Python`, `Web Development`
- **6 Curated YouTube Embed URLs (`resources.js`):**
  - One embed URL per topic above
- **10 Curated External Study Material Links (`materials.html`):**
  - Computer Science: *Programming in C* (2), *Data Structures* (2)
  - Mechanical Engineering: *Thermodynamics* (2), *Fluid Mechanics* (1)
  - Electronics and Communication Engineering: *Digital Electronics* (2), *Microprocessors* (1)
- **Initial Domain Taxonomy:**
  - Branches referenced across files: Computer Science (`CSE`), Electronics & Communication (`ECE`), Mechanical Engineering (`MECH`), Civil (`CIVIL`), Electrical (`EEE`), and `Government_Services` (UPSC, NTA).
- **Brand Origin:** Slogan `"Innovate. Learn. Excel."` and primary purple accent (`#6828a7`) can be noted as historical brand references.

---

## 6. Verified Defects, Duplications & Technical Debt

### Critical / Broken Functionality
1. **`tut.js` line 18 (`ReferenceError`):** `redirectToResources()` defines `let topic = document.getElementById("branch").value;` but interpolates undefined `branch` into ``resources.html?branch=${encodeURIComponent(branch)}``. Furthermore, `resources.html` never reads URL query parameters.
2. **`test.js` missing topics (`TypeError`):** `index.html` lets users select `algorithms` and `operating-systems`, but `questionBank` only defines `c` and `data-structures`. Selecting the missing topics crashes `test.js` at runtime.
3. **`test.js` direct-access crash:** Opening `test.html` without first visiting `index.html` crashes on `topic.toUpperCase()` because `localStorage` values are `null`.
4. **`test.js` malformed answer keys:**
   - `c.medium` Q10: option is `"*"`, answer is `"B)*"` (impossible to score correct).
   - `c.hard` Q6: option is `"BQuick Sort"`, answer is `"Quick Sort"` (impossible to score correct).
5. **`chatbot.html` malformed URL:** Appends `encodeURIComponent(userInput)` directly to `https://aistudio.instagram.com/ai/992426659173592/?utm_source=share` with no parameter name or `&`.
6. **`trail.html` dead links:** Points to non-existent `tutorial.html`, `progress2.html`, and `materials2.html`.

### Security Flaws
1. **Plaintext credentials in `localStorage` (`sign.html`):** Passwords stored unhashed in browser storage, accessible to any script, keyed directly by raw username (allowing namespace collisions with `selectedTopic` etc.).
2. **DOM XSS sinks:** `progress.html` writes unescaped user-supplied `studentName` via `innerHTML`. `materials.html` / `materials.js` also build DOM nodes with `innerHTML` string interpolation.
3. **Client-side grading (`test.js`):** All correct answers are shipped to the browser before submission.

### Duplicated / Obsolete / Unnecessary Code
- `trail.html` duplicates `dash.html` with stale broken links.
- `materials.css` and `materials.js` duplicate the inline `<style>` and `<script>` inside `materials.html`, and `materials.js` queries the wrong element ID (`study-materials` vs `branches`).
- `canva_test.html` is an unlinked standalone embed experiment.
- `index.html` includes an unused `#testDetails` hidden block referencing an undefined `startTest()` function.
- `style.css` includes unused selectors (`.question-container`, `.option-container`, `.option-label`) and identical `button` / `button:hover` color (`#6828a7`).
- `sign.html` omits `<!DOCTYPE html>` and `<html>` opening tags, and declares `display: flex;` followed by `display: none;` on `.loading-screen`.
- `resources.css` line 9 contains invalid CSS: `background:blue (255, 255, 255);`.
- `test.js` uses biased `.sort(() => Math.random() - 0.5)`, repeats `sizeof(int)` and recursion stack questions, and does not disable inputs/submit button after grading.
- `resources.js` reads `event.target.textContent` instead of `data-topic`, and has a slightly quirky C flashcard (`==` vs `===` in C).

---

## 7. Missing Functionality (Compared to Zenex 2.0 Vision)
- Real backend API (FastAPI), relational database (PostgreSQL), migrations (Alembic), and cache/pub-sub (Redis)
- Real authentication, session/JWT handling, password hashing, and role-based access control
- Persistent storage for quiz attempts, scores, bookmarks, flashcards progress, and user profiles
- Real analytics replacing random mock data in `progress.html`
- Peer-to-peer learning features: study rooms, real-time messaging (WebSockets), doubt resolution, peer resource sharing
- Live audio/video collaboration (LiveKit)
- Real AI assistant integration replacing the broken redirect in `chatbot.html`
- Modern frontend build tooling (React, TypeScript, Vite, Tailwind CSS, Framer Motion) and hybrid light/dark design system
- Accessibility landmarks, ARIA labels, keyboard navigation, and consistent responsive layouts
- `.gitignore`, `README.md`, Docker configuration, CI, and automated test suites

---

## 8. Files Proposed for Future Replacement or Archival

> **No files were moved, deleted, or modified in Phase 00.**

| File(s) | Proposal | Target Phase | Reason |
| --- | --- | --- | --- |
| `trail.html` | Archive to `legacy/` | Phase 09 (or Phase 01 cleanup) | Obsolete duplicate of `dash.html` with broken links |
| `materials.css`, `materials.js` | Archive to `legacy/` | Phase 03 / Phase 09 | Unreferenced duplicates; wrong DOM ID in `materials.js` |
| `canva_test.html` | Archive to `legacy/` | Phase 09 | Standalone embed experiment, unlinked |
| `sign.html` | Archive to `legacy/` after replacement | Phase 02 | Replaced by real auth module |
| `dash.html` | Archive to `legacy/` after replacement | Phase 01/02 | Replaced by React Dashboard shell |
| `tut.html`, `tut.css`, `tut.js` | Archive to `legacy/` after replacement | Phase 03 | Replaced by taxonomy explorer |
| `materials.html` | Extract 10 links → archive to `legacy/` | Phase 03 | Replaced by Materials module |
| `resources.html`, `resources.css`, `resources.js` | Extract 36 flashcards + 6 videos → archive to `legacy/` | Phase 03 | Replaced by Flashcards & Video module |
| `index.html`, `style.css`, `script.js`, `test.html`, `test.js` | Extract & fix 60 MCQs → archive to `legacy/` | Phase 04 | Replaced by CYOT Quiz Engine |
| `progress.html` | Archive to `legacy/` after replacement | Phase 05 | Replaced by real analytics dashboard |
| `chatbot.html` | Archive to `legacy/` after replacement | Phase 08 | Replaced by real AI learning assistant |

---

## 9. Recommended Next Step
Proceed to **Phase 01 — Monorepo & Foundation Setup** only when explicitly requested. Before starting Phase 01, decide whether existing root static files should stay in place until Phase 09 or be relocated into `legacy/` during Phase 01 to keep the monorepo root clean.
