# Anonymous suggestions form

A Google Form of the team account (everest@go.ugr.es), like that of the Borreguiles app and
MonitorEO, for people without a GitHub account. It collects no email addresses ("Collect email
addresses: Do not collect") and anyone with the link can answer.

**Title:** MonitorEO4Restoration – suggestions and errors
**Description:** Tell us what you wanted to do, what happened, or what you would change. This form
is anonymous: we cannot answer you. To follow the answer, use GitHub (Report an error / Suggest a
change in the app).

| # | Question | Type | Options |
|---|---|---|---|
| 1 | What is it about? | Multiple choice, required | Something does not work · A suggestion · A question about the protocol · Other |
| 2 | Part of the app | Multiple choice | 1 · Fire · 2 · Burn severity · 3 · Land-cover mask · 4 · Habitat Functional Types · 5 · Plots · 6 · Export and field sheets · Installation / opening the app · Other |
| 3 | Version | Short answer | (prefilled by the app) |
| 4 | Computer | Multiple choice | Windows · macOS · Linux |
| 5 | Country of the fire | Short answer | |
| 6 | Describe it | Paragraph, required | |
| 7 | Text of the error or of "Engine messages" | Paragraph | |
| 8 | Link to screenshots (optional) | Short answer | |

**Connecting it to the app:** in the form, ⋮ → *Get pre-filled link*, write `0.0.0` in *Version*,
*Get link*, and copy:
- the part before `?` into `FORM_URL` in `firetran/links.py`;
- the `entry.<number>` of the version into `FORM_VERSION_FIELD`.

Then add it to `.github/ISSUE_TEMPLATE/config.yml` (commented lines there).
