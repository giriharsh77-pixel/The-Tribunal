# Turn 10F verification

Turn 10F adds offline payload regressions for the seven configured Version 2 identities,
Flint's omitted reasoning parameter, administrator-configured omissions, zero-price/no-fallback
provider policy, and existing quota behavior. The Flint diagnostic succeeded only when
reasoning was omitted; the original Version 2 HTTP 400 and GLM HTTP 429 observations were not
replayed live. No live calls or credentials were used in this verification.
