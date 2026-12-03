# Rule reference

The checker emits JSON objects with `file`, `rule_id`, `severity`, and a short message. File paths are relative to the selected scan root.

| Rule | Severity | Meaning |
|---|---|---|
| `invalid-svg` | error | XML is malformed or its document element is not `<svg>`. |
| `doctype-rejected` | error | A DTD or entity declaration is present; it is rejected before parsing. |
| `unsafe-element` | error | A `<script>` element is present. The source is never executed. |
| `event-handler-attribute` | error | An inline event-handler attribute such as `onload` or `onclick` is present. |
| `dangerous-reference` | error | An href uses `javascript:` or `vbscript:`. |
| `invalid-viewbox` | error | The root `viewBox` is not four finite numbers with positive width and height. |
| `duplicate-id` | error | More than one element declares the same ID. |
| `file-too-large` | error | The SVG exceeds the 2 MiB per-file limit. |
| `missing-viewbox` | warning | The root has no `viewBox`; check scaling and cropping in the consuming layout. |
| `unresolved-fragment` | warning | An internal `href="#id"` or `url(#id)` points to no declared ID. |
| `external-reference` | warning | An href or CSS URL is not a local fragment. The checker never follows it. |
| `data-reference` | warning | An embedded data URI is present. It is not fetched, decoded, or trusted. |
| `foreign-object` | warning | Embedded foreign content needs a separate review. |
| `missing-accessible-name` | warning | The SVG lacks a root accessible name and is not marked decorative. |
| `missing-reduced-motion-indicator` | warning | Recognized motion is present but no reduced-motion marker appears in this SVG's embedded CSS. |
| `unbounded-animation` | warning | An indefinite repeat marker is present. Verify pause, stop, or reduced-motion behavior in context. |

This rule set is not exhaustive. In particular, the tool does not determine whether a reduced-motion override wins the CSS cascade or whether a `title` is appropriate for a given use.
