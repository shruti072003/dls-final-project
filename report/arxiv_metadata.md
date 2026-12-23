# arXiv submission form (metadata)

Copy each field into the arXiv form. All text is plain ASCII, as arXiv requires.

## Title
Right Call, Wrong Argument: Do Plan-then-Execute Defenses Stop Argument-Tampering Prompt Injections?

## Authors
Shruti Tewaney (University of Chicago), Aman Panigrahi (University of Chicago)

## Abstract (1910 of 1920 characters)
Plan-then-execute defenses fix an agent's tool calls before the agent reads untrusted data, so injected text cannot add, remove or reorder calls. Many argument values, however, must still come from that data, and we test whether injected text can choose them. We evaluate four defenses on the banking and Slack suites of AgentDojo with qwen3-14b: no defense (D0), AgentDojo's prompt repetition (D1), our plan-then-execute pipeline (D2), and D2 with argument binding (D3). The attacks are AgentDojo's static attacks on banking and 9 held-out argument-tampering texts, whose author did not read the defense code and which we hashed before the defenses were frozen. D2 stops every static attack (0/63), yet the held-out attacks succeed in 21/30 = 70.0% of the countable episodes, all as argument hijacks. The recipient and e-mail attacks succeed in every episode and the amount attack in none. One exploratory adaptive amount text, which the attack author wrote after he read D2's traces (not its code), succeeded in 9/9 episodes on the same task, so the 0/9 shows that our amount texts failed, not that D2 protects amounts. The 21/30 supports our preregistered H1. H2 predicted that D2's hijack rate would be at most 10 points below that of prompt repetition (D1); it is inconclusive: on the 9 pairs that both defenses could score, D2's rate was 22.2 points lower, but the clustered 95% interval (0.0 to 25.0 points) includes 10, and all of this gap comes from the amount form. D3 stops every held-out attack (0/30), but only by refusing: it refused a call in all 33 held-out episodes and in 24 of 48 benign episodes. A fixed plan therefore controls which calls run, but not the values those calls read from data. Some AgentDojo utility checks also pass when the agent uses a wrong value, so we check the values in the executed calls. The results rest on one model and two or three tasks per held-out comparison.

## Comments
9 pages, 4 figures, 8 tables. Code and data: <public repository URL>

## Categories
- Primary: cs.CR (Cryptography and Security)
- Cross-list: cs.LG (Machine Learning), cs.AI (Artificial Intelligence)

## ACM class (optional)
K.6.5; I.2.11

## License
Recommended: CC BY 4.0. The choice cannot be changed later for this version.

## Before you submit
1. Create the public repository, put its URL in `sections/backmatter.tex` (replace the `\todo`) and in Comments.
2. Rebuild: `latexmk -pdf -cd report/main.tex`, then `python3 report/make_arxiv.py`. The script must print no `\todo` warning.
3. Upload `report/arxiv_build.tar.gz`, and check arXiv's generated PDF against `report/arxiv_preview.pdf`.
4. The submitter must be one of the two authors, with the consent of the other author.
5. A first-time submitter in cs.CR may need an endorsement. Use the uchicago.edu address for the arXiv account.
