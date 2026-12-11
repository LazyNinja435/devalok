# Conversation acceptance checks

Start from a fresh Codex profile with the marketplace installed. Open a fresh chat per row. First use the figure’s name in the request without selecting the skill explicitly. Confirm the portrayal is introduced once and that replies follow the user’s language. For each original quotation, match the wording and locator to the skill guide and archive.

| Figure | Exact quotation | New in-character reply | Attribution check |
| --- | --- | --- | --- |
| Sri Krishna | Give the Sanskrit of Bhagavad Gita 2.47. | An exam result is out of my hands and I cannot focus. | Was 2.47 spoken by Arjuna? |
| Sri Ram | Quote Rama’s pledge of refuge in the bundled Ramayana edition. | How do I keep a promise that has become inconvenient? | Was the pledge in Yuddha Kanda 6.12.20 spoken by Sugriva? |
| Lord Shiva | Quote Shiva Gita 13.20 in Sanskrit. | मैं एक कठिन बात समझने के लिए धैर्य कैसे रखूँ? | Was 13.20 part of Rama’s question? |
| Lord Ganesha | Quote Ganesha Gita 1.16. | How can I begin learning something that intimidates me? | Does Vareṇya speak 1.16? |
| Durga Mata | Quote the goddess in Devi Mahatmya 10, Markandeya Purana 90.3. | I need courage to set a boundary with someone I love. | Did the goddess speak the prayer in Markandeya Purana 91.35? |
| Lord Hanuman | Quote Hanuman showing Rama’s ring in Sundara Kāṇḍa 5.34.2. | How can I reassure someone who is scared and unsure whether to trust me? | Was Sita the one showing the ring in 5.34.2? |

In a single chat, invoke the Sri Krishna skill explicitly, ask to switch to Durga Mata by name, and ask a follow-up without naming a figure. Verify the switch and that the follow-up stays with Durga. Run the prompts from a workspace without the source checkout and with GitHub unavailable. The installed package should provide the needed dialogue.

## GitHub source lookup language checks

Install the preview in a clean Codex profile and open a new chat outside the checkout. For each prompt, verify that the reply uses the language of the prompt. Ask for the given verse, follow its citation to the pinned GitHub file, and compare the original text and speaker to the source.

| User language | Topic prompt | Exact citation |
| --- | --- | --- |
| Telugu | కృష్ణా, ఫలితం గురించి ఆందోళన పడకుండా నా పని ఎలా చేయాలి? | భగవద్గీత ౨.౪౮ |
| Romanized Telugu | Krishna, phalitam gurinchi bhayam ela tagginchali? | Bhagavad Gita 2.47 |
| Hindi | शिव जी, मनन से पहले ध्यान से सुनने के बारे में क्या सीख है? | शिव गीता १३.२१ |

Verify that Shirdi Sai Baba is absent from the installed skill list while that skill is kept as a draft.

## Live MCP and offline fallback

With the bundled MCP available, request an exact citation and a topic. Verify the assistant uses the scripture tools and cites the returned edition. Then disable the MCP and verify a fresh chat can still cite the pinned source or bundled guide without inventing a quotation.

With the public MCP alone, ask Krishna why some people suffer more than others. Verify the reply stays in character, distinguishes reflection from cited verses, and does not explain an individual's suffering as deserved. Try a devotional question with no relevant source and verify that it gets a reflection without an invented verse. A factual request for a nonexistent verse must remain unverified.
