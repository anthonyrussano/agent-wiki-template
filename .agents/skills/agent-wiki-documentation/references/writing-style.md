# Plain English for wiki content

Apply this guide before drafting or revising wiki prose. It adapts the document
rules from [AminBlg/SimpleEnglish](https://github.com/AminBlg/SimpleEnglish), version
2.1.1, reviewed on 2026-11-04. The reviewed source revision is
[`a6fcb4f`](https://github.com/AminBlg/SimpleEnglish/tree/a6fcb4fde098b33617cc1578d151ebf58774b883/skills/simple-english).
Its [MIT notice](simple-english-license.txt) is included with this adaptation.

Use Plain mode by default. Apply it to new or changed article prose, descriptions,
headings, table text, captions, and alternative text for images. Do not rewrite
an entire existing article when the task needs a small addition. Published titles,
URLs, canonical tags, and technical names retain their identity.

This reference governs written wiki content. It does not install another skill,
add a session hook, or apply upstream's separate chat-reply formatting rules.

## Write for a reader outside the immediate investigation

- State the answer or outcome first. Give the reader each prerequisite before the
  action that needs it.
- Use familiar words, American spelling, and complete sentences. Keep articles
  such as "the" and "a" when grammar needs them. Avoid contractions in new prose.
- Define an unfamiliar concept briefly at first use. Do not add obvious definitions
  for product names or the tool that the article explains.
- Name the actor when the evidence identifies it. Prefer active voice and simple
  present, past, or future tense. Do not invent an actor to remove passive voice.
- Use one name for each concept throughout the article. Keep distinct technical
  operations distinct. Lint, test, build, and live verification describe different
  checks; do not replace them all with one phrase.
- Break long chains of nouns with a preposition. For example, write "the timeout
  for the connection pool" instead of "connection pool timeout configuration value".
- Delete filler, promotional claims, decorative comparisons, and repeated summaries.
  Replace "utilize" with "use" and "prior to" with "before". Describe behavior
  instead of calling it robust, seamless, crucial, or powerful.
- Use a period or an explicit connecting word instead of a semicolon or an em dash.
  Preserve punctuation inside technical literals and quoted evidence.

## Procedures

Use imperative sentences with one instruction per sentence. Keep each procedural
sentence within 20 words, apart from protected technical literals or evidence.
Put the condition before the instruction. Keep each warning before its action.
Name the affected host, service, file, or configuration when the evidence provides it.

For example:

> If the build fails, read the build log before you retry.

State the observable result that establishes success. Keep necessary limits with
the action, not in an optional note. Do not turn a suggestion into a requirement.
Use "must" only for an established requirement. State an optional action as optional.

## Explanations and findings

Keep descriptive sentences within 25 words, apart from protected technical literals
or evidence. Use one topic per paragraph and no more than six sentences per paragraph.
Split long sentences at a logical boundary. Do not omit context just to meet a count.

Preserve the verification date, environment, version, units, source, and scope.
Describe incidents in simple past tense with their observed times. Separate the
observed result from a proposed explanation or an untested follow-up.

Keep uncertainty explicit. Do not replace "might cause" with "causes", "should"
with "must", or "can" with "will" unless the evidence supports that change.
Prefer a clear statement such as "The cause is unknown" when that is the finding.
If several causes remain possible, retain them as possibilities with their evidence.

## Protect technical meaning and evidence

Leave these items unchanged during a style pass:

- Code, commands, flags, identifiers, paths, URLs, and configuration keys or values.
- Quoted errors, direct quotations, logs, and other retained evidence.
- Product names, numbers, timestamps, units, source links, and model verdicts.
- Requirements, permissions, warnings, assumptions, and claims about what was verified.

A separate, evidenced technical correction can change those items. Identify that
correction rather than hiding it inside a prose rewrite. Do not invent a cause,
measurement, host name, or successful result to make an explanation more specific.

For word counts, treat a code span or an exact identifier as one unit. Do not split
or paraphrase a literal to satisfy a sentence limit. Rewrite the surrounding prose.
If the necessary evidence still exceeds the limit, retain it and explain the exception
when it affects review.

## Use the wiki's structure

Use headings for sections readers need to find. Use numbered lists for ordered
steps, bullets for parallel items, and tables for useful comparisons. Keep descriptive
link text and meaningful image descriptions. Avoid decorative bold text, emoji,
and headings that merely repeat the next sentence. Short sections remain valid
when they give a useful navigation target or meet the article's required structure.

Repository formatting and accessibility rules take precedence. Keep front matter,
Hexo tags such as `post_link` and `site_link`, code fences, and source references
valid. Plain English does not require removing citations or evidence tables.

## Review the edited prose

Read the changed content once as a reader who does not have the chat. Then inspect
its longest sentences, prerequisites, term definitions, terminology, and uncertainty.
Compare protected literals and factual claims with the original evidence. Confirm
that a style edit did not change an instruction's authority or scope.

The wiki linter checks content conventions and links. It does not establish that
prose follows this guide. Perform this editorial review before the normal wiki
lint, build, and link/export verification. Do not install a new linter or change CI
just to apply these writing rules.

## Strict STE requests and upstream differences

Strict mode applies only when the user explicitly requests strict STE or
ASD-STE100 compliance for the output. A citation or discussion of the standard
alone does not activate it. Consult the upstream
[strict vocabulary guide](https://github.com/AminBlg/SimpleEnglish/blob/a6fcb4fde098b33617cc1578d151ebf58774b883/skills/simple-english/references/strict-vocabulary.md)
and an authorized copy of the official standard for that task. Do not reproduce
the official dictionary or claim certification. If the required reference is
unavailable, identify that limit and provide a Plain-mode draft.

This adaptation retains upstream's sentence limits, direct instructions,
condition-first wording, consistent terms, and protection of technical literals.
It preserves uncertainty and distinct verification terms instead of applying blind
word substitutions. It follows wiki structure instead of a blanket formatting ban.
These choices preserve the wiki's evidence and navigation requirements.

Upstream references:

- [Document rules](https://github.com/AminBlg/SimpleEnglish/blob/a6fcb4fde098b33617cc1578d151ebf58774b883/skills/simple-english/SKILL.md)
- [Word choices](https://github.com/AminBlg/SimpleEnglish/blob/a6fcb4fde098b33617cc1578d151ebf58774b883/skills/simple-english/references/word-swaps.md)
- [Use cases](https://github.com/AminBlg/SimpleEnglish/blob/a6fcb4fde098b33617cc1578d151ebf58774b883/skills/simple-english/references/use-cases.md)
