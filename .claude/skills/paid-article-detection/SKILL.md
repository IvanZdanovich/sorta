---
name: paid-article-detection
description: Use when deciding if an article, review, "best of" list, study, or statistic can be trusted as a source - finding sponsored posts, hidden partnerships, commissions, free products, commissioned research, and publications owned by a seller. Not for writing your own research report; use documentation-writing.
---

# Intent

Produce a verdict on who gained from an article, with the proof for it, so that no paid claim is used as evidence.
When entries conflict or none applies, treat the source as paid until the money is explained, and never accuse anybody in public without proof.

# Steps

FLOW: SCAN → TRACE → JUDGE → REPLACE

SCAN — Scan the page with `python3 -I references/check_article_for_payment.py <url>`.
Done when you have its verdict and read the lines it quotes on the page itself.

TRACE — Trace the money that the page does not mention, with `references/owners-free-products-and-commissions-as-hidden-payment.md`.
Done when the author, the publication, its owner, and the company that gains each have one line. Did the scan say "DECLARED PAID"? If yes, skip this step. If not, do it, also after "NO SIGN FOUND".

JUDGE — Judge the source with one label from `# Output Shape`.
Done when each label has a quoted line or an address as its proof.

REPLACE — Replace each paid source with one that has nothing to gain, or drop the claim.
Done when no claim in your work rests on a source labelled paid, tied, or seller.

# References

No label on the page, but somebody may gain: `references/owners-free-products-and-commissions-as-hidden-payment.md`
Scanning one or more addresses for labels and links: `references/check_article_for_payment.py`

# Reasoning Principles

PAID_ARTICLE_NEVER_USED_AS_EVIDENCE_EVEN_IF_LABELLED — A label is honest about the money; it does not make the claim true.
Wrong: cite a sponsored feature because it was open about it. Its sponsor chose what you read, and what is missing.
Check: no paid page is cited for a fact, a ranking, or a number. Its original data, if public, was read instead.

NO_SIGN_FOUND_NEVER_WRITTEN_AS_INDEPENDENT — Payment without a label is hidden on purpose.
Wrong: write "independent review" after an empty scan. Researchers estimated that 96% of paid brand posts on Twitter had no label.
Check: the text says "no sign of payment found", with the date and what was looked at.

WHO_GAINS_ASKED_BEFORE_WHO_PAID — Name the company that earns more if readers believe the article.
Wrong: look only for the word "sponsored". Most payment is indirect: a job, a share, a free trip, a commission, or an owner.
Check: the verdict names the company that gains, or says that nobody does.

LABEL_READ_AT_TITLE_END_SIDE_BOX_AND_ADDRESS — Look for "sponsored", "partner content", "advertorial", "Anzeige", or "lokowanie produktu".
Wrong: read only the top. In a test, one notice stood in a side box, and two paid features were known only by small lines around the text.
Check: the first lines, the last lines, the side boxes, and the address were read.

LABEL_OF_ANOTHER_ARTICLE_OR_BANNER_NOT_COUNTED — Menus and "read next" boxes carry labels too.
Wrong: search the page for "sponsored". A clean article then looks paid, because a box beside it links to a paid one.
Check: the quoted label stands in the article itself and is not a link to another page.

SELLER_TRUSTED_ON_HOW_ITS_PRODUCT_WORKS_ONLY — Documentation says what a setting does, and its owner knows best.
Wrong: cite the same company for "teams save 40%". It gains from the number and chose how to count.
Check: a seller's page is cited for a feature, a price, or a limit, never for a benefit, a comparison, or a market.

SAME_CLAIM_FROM_THREE_SITES_TRACED_TO_ONE_ORIGIN — Follow each link until a page has the data itself.
Wrong: count ten articles as ten proofs. All of them repeat one press release.
Check: each number has the address of the first page that published it, and that page got its own label.

SUSPICION_WRITTEN_AS_FACTS_NOT_AS_ACCUSATION — Say what stands on the page, and leave the conclusion open.
Wrong: publish "this author took money" because of three links. A false accusation harms a person and can break the law.
Check: each sentence about a person or a publication quotes a line, a link, or a register that anybody can open.

# Output Shape

SOURCE_TABLE_LABEL_PROOF_WHO_GAINS_AND_USE — Give each source one row, with one of these labels: paid, seller, tied, commission, unclear, no sign found.
Wrong: write "seems biased". Nobody can check it or repeat it.
Check: each row has a proof that another person can open, and the use that follows from the label.

```text
source                    | label         | proof                                   | who gains  | use
/fabric-worth-it          | paid          | "Lokowanie produktu: summ-it" below title | summ-it    | none
/ai-crawler-report        | seller        | menu has "Pricing" and "Get a demo"     | the host   | product facts only
/best-vpn                 | commission    | "we may earn an affiliate commission"   | publisher  | list of names, no ranking
/state-of-testing         | tied          | "commissioned by Acme" on page 2        | Acme       | none
/court-ruling             | no sign found | read 2026-12-31; owner and author looked up | nobody | yes, beside the ruling
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference file.
CLAIMS_STAND_WITHOUT_PAID_CHECK — Confirm that every claim still has a source after all rows labelled paid, seller, tied, or commission are removed.
