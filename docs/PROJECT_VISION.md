# Zenex 2.0 — Project Vision

## Identity
- **Project Name:** Zenex (evolving into **Zenex 2.0**)
- **Repository:** `https://github.com/SurajPrathipati/Zenex`
- **Legacy Tagline (Zenex 1.0 `sign.html`):** *Innovate. Learn. Excel.*
- **Zenex 2.0 Product Vision:** *Learn Together. Grow Together.*

## Problem Statement
Zenex 1.0 originated as a static, client-side HTML/CSS/JS prototype demonstrating basic self-study tools:
- Branch-organized study material links
- Topic-based flashcards and embedded YouTube videos
- A timed MCQ quiz generator ("CYOT" — Create Your Own Test)
- A mock progress report chart view
- A placeholder external chatbot link
- A client-side-only sign-in/sign-up screen

However, Zenex 1.0 has no backend, no database, no real authentication, no persistent progress tracking, no real-time collaboration, and no peer-to-peer learning workflows.

## Zenex 2.0 Mission
Transform Zenex from a single-user static resource prototype into a **real-world peer-to-peer learning ecosystem** where learners can:
1. Discover and curate structured learning paths, study materials, flashcards, and video tutorials across engineering branches and competitive exam tracks.
2. Practice with real, validated, persistent assessments ("CYOT") and track actual performance trends over time.
3. Learn collaboratively through real-time messaging, study rooms, peer doubt resolution, and live video/audio sessions.
4. Track meaningful growth with backend-verified progress analytics and peer contributions.

## Target Users (Planned / Assumption)
- **Learners / Students:** Engineering students (starting from the existing CSE, ECE, Mechanical, Civil, EEE branches) and competitive exam aspirants (existing `Government_Services`: UPSC, NTA track).
- **Peer Mentors / Contributors:** Learners who share curated resources, contribute verified quiz questions, host study sessions, and answer peer doubts.
- **Moderators / Administrators:** Platform stewards managing content quality, taxonomy, and community safety.

## Guiding Product Principles
1. **Real Functionality Over Mocks:** Replace all hardcoded random/mock flows (especially `progress.html` and `localStorage` auth) with real backend-persisted workflows.
2. **Preserve Valuable Content:** Carry forward existing curated material links, 36 flashcards, 6 video embeds, and validated quiz questions (with data bugs fixed) into structured database seed data.
3. **Premium Hybrid Light/Dark Experience:** Consistent design tokens, responsive layouts, purposeful motion (Framer Motion), and accessible typography.
4. **Incremental, Verified Delivery:** One phase at a time, vertical slices across database, API, and frontend, verified with automated tests.
