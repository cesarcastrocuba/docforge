---
title: {{ ("[TODO: " ~ draft_title ~ "]") | json }}
subtitle: "[TODO: Organization / Subtitle]"
doc_type: "presentation"
language: {{ language | json }}
template: "modern"
{% if topic %}topic: {{ topic | json }}
{% endif %}{% if slides %}slides: {{ slides }}
{% endif %}---
<!-- layout: title -->
# [TODO: {{ draft_title }}]
[TODO: Executive Presentation Subtitle]

Note:
[TODO: Opening speaker notes for presentation introduction]

---
<!-- layout: content -->
# [TODO: Executive Summary]
- [TODO: Key finding or strategic takeaway 1]
- [TODO: Key finding or strategic takeaway 2]
- [TODO: Key finding or strategic takeaway 3]

Note:
[TODO: Detailed speaker notes for slide 2]

---
<!-- layout: section -->
# [TODO: Core Architecture & Results]
[TODO: Section overview narrative]

Note:
[TODO: Transition notes into technical results]

---
<!-- layout: content -->
# [TODO: Detailed Metrics]
- [TODO: Point A]
- [TODO: Point B]

Note:
[TODO: Deep dive speaker notes]

---
<!-- layout: closing -->
# [TODO: Concluding Remarks & Next Steps]
[TODO: Contact details / Q&A]

Note:
[TODO: Final closing remarks for the audience]
