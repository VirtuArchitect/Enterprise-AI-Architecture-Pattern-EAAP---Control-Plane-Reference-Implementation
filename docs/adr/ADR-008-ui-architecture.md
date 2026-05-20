# ADR-008: React + TypeScript + Vite + Tailwind UI Architecture

**Status:** Accepted  
**Date:** 2026-05-16  

---

## Decision

Use React 18 + TypeScript 5 + Vite + Tailwind CSS for the operator dashboard.

## Rationale

- React: mature ecosystem, large talent pool, suitable for enterprise dashboard
- TypeScript: typed interfaces mirror Python Pydantic models — type errors caught at compile time
- Vite: fast HMR for development; production builds are small static assets deployable on any CDN or nginx
- Tailwind: utility-first, no runtime CSS-in-JS, small production bundle
- TanStack Query: handles server state, caching, refetch intervals for approval polling

## UI Pages

1. **Dashboard**: platform health, pending approvals count, governing rules reference
2. **Submit Request**: intent form → live pipeline result with all 11 GR evaluations
3. **Approvals**: T1/T2/T3 pending approvals with approve/reject workflow
4. **Audit Log**: chain lookup, integrity verification, event timeline

## Air-Gapped Deployment

The built React app is served as static files by nginx (no CDN required). All API calls go to internal service URLs. No external CDN or font service dependencies in production builds.

## Consequences

- UI is a separate deployable (port 3000)
- All type definitions in `ui/src/types/eaap.ts` must be kept in sync with Python models
- No SSR — pure SPA is acceptable for an operator dashboard
