# R3 AMBIGUOUS TODO — manual review

> Generated: 2026-05-19T21:37:00.733Z
> Total: 58 sites across 24 files

Pattern: `const X = i18n.t(...)` at component body root, used inside JSX later.
Could be:
- (A) intentional pre-render formatting (e.g. heavy interpolation) → KEEP `i18n.t`
- (B) just a label that should be reactive → migrate to `t` (parent already has hook)

Decide per-site. Test by switching language and confirming the label updates.

| File | Line | Function | Const name |
|------|------|----------|------------|
| `app/(tabs)/index.tsx` | 281 | `<anon>` | `label` |
| `app/(tabs)/index.tsx` | 282 | `<anon>` | `title` |
| `app/(tabs)/profile.tsx` | 53 | `ProfileScreen` | `roleLabel` |
| `app/(tabs)/profile.tsx` | 55 | `ProfileScreen` | `roleLabel` |
| `app/(tabs)/profile.tsx` | 56 | `ProfileScreen` | `roleLabel` |
| `app/(tabs)/reports.tsx` | 123 | `<anon>` | `riskLabel` |
| `app/(tabs)/reports.tsx` | 127 | `<anon>` | `carTitle` |
| `app/(tabs)/reports.tsx` | 129 | `<anon>` | `verdict` |
| `app/(tabs)/requests.tsx` | 166 | `<anon>` | `statusLabel` |
| `app/(tabs)/requests.tsx` | 167 | `<anon>` | `title` |
| `app/(tabs)/requests.tsx` | 169 | `<anon>` | `typeLabel` |
| `app/(tabs)/requests.tsx` | 170 | `<anon>` | `typeLabel` |
| `app/auto-request/[id].tsx` | 635 | `<anon>` | `inspectorLine` |
| `app/auto-request/[id].tsx` | 636 | `<anon>` | `inspectorLine` |
| `app/auto-request/create.tsx` | 358 | `CreateRequestScreen` | `selectedCitiesText` |
| `app/booking-confirmation.tsx` | 32 | `BookingConfirmationScreen` | `preferredDate` |
| `app/booking/live-tracking.tsx` | 143 | `LiveTrackingScreen` | `statusLabel` |
| `app/booking/live-tracking.tsx` | 144 | `LiveTrackingScreen` | `etaShort` |
| `app/booking/stage3-confirm.tsx` | 83 | `LiveActivityRow` | `timeLabel` |
| `app/booking/stage3-confirm.tsx` | 84 | `LiveActivityRow` | `timeLabel` |
| `app/chat/[id].tsx` | 306 | `<anon>` | `senderLabel` |
| `app/chat/[id].tsx` | 306 | `<anon>` | `senderLabel` |
| `app/inspection-preview.tsx` | 245 | `ReportBody` | `riskLabel` |
| `app/inspection-preview.tsx` | 246 | `ReportBody` | `riskLabel` |
| `app/inspection-preview.tsx` | 247 | `ReportBody` | `riskLabel` |
| `app/inspection-preview.tsx` | 249 | `ReportBody` | `verdictLabel` |
| `app/inspection-preview.tsx` | 250 | `ReportBody` | `verdictLabel` |
| `app/inspection-preview.tsx` | 251 | `ReportBody` | `verdictLabel` |
| `app/inspector/exposures.tsx` | 228 | `ExposureCard` | `title` |
| `app/inspector/exposures.tsx` | 228 | `ExposureCard` | `title` |
| `app/inspector/jobs.tsx` | 209 | `<anon>` | `statusLabel` |
| `app/inspector/jobs.tsx` | 212 | `<anon>` | `actionLabel` |
| `app/inspector/jobs.tsx` | 214 | `<anon>` | `actionLabel` |
| `app/inspector/jobs.tsx` | 215 | `<anon>` | `actionLabel` |
| `app/inspector/public-profile.tsx` | 99 | `InspectorPublicProfileScreen` | `role` |
| `app/inspector/public-profile.tsx` | 100 | `InspectorPublicProfileScreen` | `role` |
| `app/inspector/public-profile.tsx` | 101 | `InspectorPublicProfileScreen` | `role` |
| `app/inspector/public-profile.tsx` | 102 | `InspectorPublicProfileScreen` | `role` |
| `app/inspector/verification.tsx` | 240 | `InspectorVerificationScreen` | `headline` |
| `app/inspector/verification.tsx` | 241 | `InspectorVerificationScreen` | `headline` |
| `app/inspector/verification.tsx` | 242 | `InspectorVerificationScreen` | `headline` |
| `app/organization/[id].tsx` | 612 | `ServiceCard` | `serviceName` |
| `app/organization/[id].tsx` | 615 | `ServiceCard` | `serviceDesc` |
| `app/provider/chats.tsx` | 86 | `renderThread` | `customerName` |
| `app/provider/performance.tsx` | 80 | `PerformanceScreen` | `respText` |
| `app/provider/workbench.tsx` | 471 | `WorkItemCard` | `overdue` |
| `app/service-marketplace/public/[id].tsx` | 210 | `PublicRequestDetail` | `budgetText` |
| `app/service-marketplace/public/[id].tsx` | 212 | `PublicRequestDetail` | `budgetText` |
| `app/service-marketplace/public/[id].tsx` | 213 | `PublicRequestDetail` | `budgetText` |
| `app/vehicles/compare.tsx` | 106 | `VehicleCompareScreen` | `km` |
| `app/vehicles/index.tsx` | 272 | `VehicleCard` | `statusLabel` |
| `src/components/OfferPackageBlock.tsx` | 298 | `OfferPackageBlock` | `headerLabel` |
| `src/components/OfferPackageBlock.tsx` | 299 | `OfferPackageBlock` | `headerLabel` |
| `src/components/OfferPackageBlock.tsx` | 300 | `OfferPackageBlock` | `headerLabel` |
| `src/components/OfferPackageBlock.tsx` | 459 | `OfferPackageCard` | `terminalCopy` |
| `src/components/OfferPackageBlock.tsx` | 460 | `OfferPackageCard` | `terminalCopy` |
| `src/components/OfferPackageBlock.tsx` | 461 | `OfferPackageCard` | `terminalCopy` |
| `src/components/ProviderCard.tsx` | 133 | `ProviderCard` | `ratingText` |
