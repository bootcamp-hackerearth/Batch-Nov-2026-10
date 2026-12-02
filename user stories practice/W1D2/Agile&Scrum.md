# W1D2 – Agile & Scrum Essentials (S1-T04)

## 1. What is Agile & Scrum? (In Simple Words)
- **Agile:** A flexible, iterative way of building software in small, usable increments rather than waiting months to deliver everything at once. It prioritizes working software, customer feedback, and adapting to change.
- **Scrum:** A lightweight framework used to practice Agile. Work is broken into short, fixed-length cycles called **Sprints** (usually 1–2 weeks) with clear roles, events, and artifacts.

## 2. Why Do We Use Agile & Scrum?
- **Early Value & Fast Feedback:** Stakeholders and trainers see working features at the end of every sprint instead of discovering issues late.
- **Lower Risk:** Small increments make bugs, scope creep, and requirement misunderstandings easy to catch and fix early.
- **Team Transparency & Ownership:** Daily check-ins and visible boards ensure everyone knows what is in progress, what is done, and where blockers exist.

## 3. Core Scrum Building Blocks & Key Terms
| Category | Term | Simple Meaning |
| :--- | :--- | :--- |
| **Roles** | **Product Owner (PO)** | Defines *what* needs to be built and prioritizes the backlog based on business value. |
| **Roles** | **Scrum Master** | Facilitates Scrum ceremonies, coaches the team, and removes blockers. |
| **Roles** | **Developers (Pod Team)** | Cross-functional members who design, code, test, and deliver the increment. |
| **Artifacts** | **Product Backlog** | Prioritized master list of all features, user stories, and fixes needed for the product. |
| **Artifacts** | **Sprint Backlog** | Subset of Product Backlog items selected for the current Sprint plus the plan to deliver them. |
| **Artifacts** | **Increment** | A tested, working piece of software completed by the end of a Sprint that meets the **Definition of Done (DoD)**. |
| **Events** | **Sprint Planning** | Team selects high-priority user stories for the sprint and breaks them into tasks. |
| **Events** | **Daily Stand-up** | 15-minute sync covering: *What I did yesterday, what I am doing today, and any blockers.* |
| **Events** | **Sprint Review** | Demo of working software to stakeholders/trainers to gather feedback. |
| **Events** | **Sprint Retrospective** | Team reflection on *what went well, what didn't, and how to improve* in the next sprint. |
| **Standards** | **User Story & Acceptance Criteria** | Requirement written as *"As a [role], I want [goal], so that [benefit]"* with clear pass/fail conditions. |
| **Standards** | **Definition of Done (DoD)** | Shared checklist (clean code, unit tests passing, PR merged, docs updated) before marking a task complete. |

## 4. Practical Application in RET-CP-02 (POS & In-Store Transaction Management)
- **How Scrum Drives RET-CP-02:** Instead of building the entire retail POS system at once, we deliver it incrementally across sprints—starting with repository setup (`W1D1`), user stories & backlog (`W1D2`), core till billing (`totals.py`, `discounts.py`), tender payments (`tenders.py`), returns (`returns.py`), and end-of-day reconciliation (`reconciliation.py`).
- **Practical User Story Example (Cashier Checkout Flow):**
  - **User Story:** *"As a Cashier, I want to scan item SKUs and automatically calculate subtotal, discounts, and tax so that I can bill customers quickly without manual math errors."*
  - **Acceptance Criteria:**
    1. Scanning a valid SKU from `sample_sku.csv` adds the item and unit price to the active cart.
    2. Applicable discounts (`discounts.py`) and tax rates are applied accurately in `totals.py`.
    3. Invalid or unknown SKUs display a clear error message without crashing the till session.
  - **Definition of Done (DoD):** Code pushed to the feature branch, `pytest` unit tests passing in `pos/tests/unit/`, peer/trainer PR reviewed, and demo output captured.

## 5. Quick 5-Point Explanation (For Pod Discussion / Review)
1. **Agile** is an iterative mindset focused on delivering working software in small, adaptable steps.
2. **Scrum** organizes Agile work into time-boxed **Sprints** using three roles (**Product Owner, Scrum Master, Developers**).
3. Requirements live in the **Product Backlog** as **User Stories** with clear **Acceptance Criteria**.
4. Four core ceremonies (**Sprint Planning, Daily Stand-up, Sprint Review, Retrospective**) keep execution aligned and transparent.
5. In **RET-CP-02**, Scrum lets our pod build, test, and demo one POS module at a time (cart totals, discounts, tenders, reconciliation) while maintaining a working product every sprint.

## 6. Doubts & Clarifications Discussed with Pod / Trainer
- **Question 1:** *How granular should user stories be for our RET-CP-02 modules—should each file in `pos/domain/` (`totals.py`, `discounts.py`, `tenders.py`, `returns.py`) be its own user story?*
  - **Resolution:** Yes—splitting by functional capability (e.g., calculating cart totals vs. applying tender payments) keeps stories small enough to complete and test within 1–2 days.
- **Question 2:** *What constitutes our Definition of Done (DoD) for W1D2 tasks?*
  - **Resolution:** Markdown documentation/stories committed cleanly, reviewed against acceptance criteria, and pushed to the designated Git branch with screenshot proof.