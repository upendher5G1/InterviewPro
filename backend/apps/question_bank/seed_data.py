"""Hand-written question content. Each tuple is (text, difficulty, keywords, reference answer)."""

HR = [
    ("Please introduce yourself and tell us what you are looking for in your next role.", "EASY", ["background", "skills", "goals", "role"], "A concise, structured introduction covering current background, key strengths, relevant experience and why this role fits."),
    ("What are your three biggest strengths, and how have they helped you at work or in projects?", "EASY", ["strength", "example", "result"], "Names real strengths and backs each with a specific example and outcome."),
    ("What is a weakness you are actively working on, and what are you doing about it?", "EASY", ["weakness", "improve", "plan", "feedback"], "Honest, genuine weakness with concrete steps taken to improve; not a disguised strength."),
    ("Where do you see yourself in five years?", "EASY", ["goals", "growth", "learning", "contribution"], "Realistic growth goals aligned to the role and the organisation, with learning plans."),
    ("Why do you want to work for our company?", "EASY", ["research", "values", "contribute", "fit"], "Shows research on the company, aligns values and skills, explains how the candidate can contribute."),
    ("Tell me about a time you worked in a team to achieve a goal. What was your role?", "MEDIUM", ["team", "role", "communication", "result"], "Situation, personal role, collaboration, and a measurable result."),
    ("Describe a disagreement with a colleague or teammate and how you resolved it.", "MEDIUM", ["conflict", "listen", "compromise", "resolution"], "Listened to the other view, focused on facts, found a resolution, kept the relationship."),
    ("How do you handle criticism or negative feedback?", "MEDIUM", ["feedback", "listen", "improve", "action"], "Listens without defensiveness, asks clarifying questions, acts and follows up."),
    ("Tell me about a time you had to adapt quickly to a change.", "MEDIUM", ["adapt", "change", "learn", "outcome"], "Describes the change, how they adjusted and learned, and the result."),
    ("How do you prioritise when you have several deadlines at once?", "MEDIUM", ["prioritise", "deadline", "plan", "communicate"], "Ranks by impact and urgency, plans, communicates trade-offs early."),
    ("What are your salary expectations, and how did you arrive at that number?", "MEDIUM", ["research", "market", "range", "negotiable"], "Gives a researched range, explains basis, shows flexibility and focus on the whole package."),
    ("Tell me about a mistake you made and what you learned from it.", "MEDIUM", ["mistake", "responsibility", "learn", "prevent"], "Owns the mistake, fixes it, and puts a prevention step in place."),
    ("How do you stay motivated when work becomes repetitive or difficult?", "EASY", ["motivation", "goals", "break", "support"], "Connects work to goals, breaks tasks down, seeks support and variety."),
    ("Describe a situation where you had to explain something complex to a non-expert.", "MEDIUM", ["simplify", "audience", "example", "confirm"], "Adapts language to the audience, uses examples, checks understanding."),
    ("How would your previous manager, teacher or mentor describe you?", "EASY", ["reliable", "example", "feedback"], "Credible description backed by examples of feedback received."),
    ("Are you comfortable with relocation, shifts or travel if the role requires it? Explain any constraints honestly.", "EASY", ["flexibility", "constraints", "honest"], "Honest, clear about constraints and flexibility."),
    ("What does professional behaviour mean to you in a workplace?", "EASY", ["respect", "punctual", "confidentiality", "accountability"], "Respect, reliability, confidentiality, accountability and communication."),
    ("Tell me about a time you went beyond what was asked of you.", "MEDIUM", ["initiative", "ownership", "impact"], "Spotted a need, took initiative, delivered measurable impact."),
    ("How would you deal with a colleague who is not pulling their weight?", "HARD", ["talk", "support", "escalate", "fairness"], "Talks to the colleague first, offers support, escalates fairly if it continues."),
    ("If you received a better offer after joining us, how would you decide whether to stay?", "HARD", ["commitment", "growth", "values", "integrity"], "Weighs growth, values and commitments honestly with integrity."),
    ("How do you manage stress and avoid burnout?", "MEDIUM", ["balance", "routine", "support", "boundaries"], "Healthy routines, boundaries, asking for help early."),
    ("Why should we hire you over other candidates?", "MEDIUM", ["strengths", "value", "evidence", "fit"], "Links specific strengths and evidence to the needs of the role without disparaging others."),
    ("How do you work with people who have different backgrounds or opinions from yours?", "MEDIUM", ["respect", "inclusive", "listen", "collaborate"], "Respectful, listens, values different views, collaborates."),
    ("What questions do you have for us?", "EASY", ["curious", "team", "growth", "expectations"], "Thoughtful questions about the team, expectations and growth."),
]

MANAGERIAL = [
    ("Tell me about a time you led a team or a project, even informally. How did you organise the work?", "MEDIUM", ["lead", "plan", "delegate", "outcome"], "Clear goal, task breakdown, delegation, progress tracking and outcome."),
    ("How do you make a decision when you have incomplete information and a tight deadline?", "HARD", ["data", "risk", "decide", "review"], "Gathers the key facts quickly, weighs risk, decides, and reviews the decision."),
    ("Describe a time you took ownership of a problem that was not strictly your responsibility.", "MEDIUM", ["ownership", "initiative", "resolved"], "Took initiative, coordinated others and resolved the problem."),
    ("How do you prioritise tasks across a team when everything seems urgent?", "HARD", ["impact", "urgency", "stakeholders", "trade-off"], "Ranks by business impact, clarifies with stakeholders, makes trade-offs visible."),
    ("A key team member misses a critical deadline. What do you do?", "MEDIUM", ["understand", "support", "replan", "communicate"], "Understands the cause, protects the delivery, supports the person, communicates up."),
    ("How do you motivate a team member who is underperforming?", "HARD", ["feedback", "goals", "support", "follow-up"], "Specific feedback, clear goals, support and regular follow-up."),
    ("Tell me about a time you disagreed with a decision from your manager. What did you do?", "MEDIUM", ["respect", "evidence", "escalate", "commit"], "Raised concerns respectfully with evidence, then committed to the decision."),
    ("How do you manage your own time when handling several projects?", "EASY", ["plan", "prioritise", "calendar", "buffers"], "Plans, prioritises, blocks time and leaves buffers."),
    ("Describe how you would onboard a new person into your team.", "MEDIUM", ["plan", "mentor", "goals", "check-ins"], "A structured plan with a mentor, early goals and regular check-ins."),
    ("How would you handle a conflict between two team members?", "HARD", ["listen", "facts", "mediate", "agreement"], "Hears both sides separately, focuses on facts, mediates to a clear agreement."),
    ("Tell me about a risk you spotted early and how you handled it.", "HARD", ["risk", "mitigation", "communicate", "outcome"], "Identified a risk, assessed it, mitigated and communicated early."),
    ("How do you give difficult feedback to someone?", "MEDIUM", ["specific", "respectful", "example", "action"], "Specific, respectful, example-based, with an agreed action."),
    ("Your project is running behind schedule and the client is unhappy. What are your next steps?", "HARD", ["assess", "options", "communicate", "replan"], "Assess the gap, present options, communicate honestly, agree a revised plan."),
    ("How do you balance quality with speed of delivery?", "MEDIUM", ["quality", "scope", "trade-off", "standards"], "Defines a quality bar, trims scope rather than standards, makes trade-offs explicit."),
    ("Describe a time you had to influence people without having authority over them.", "HARD", ["influence", "listen", "evidence", "relationship"], "Built relationships, used evidence and understood others' interests."),
    ("How do you measure the success of your team or your own work?", "MEDIUM", ["metrics", "goals", "outcome", "review"], "Clear goals and metrics, reviews outcomes, adjusts."),
    ("Tell me about a time you failed as a leader or team member and what changed afterwards.", "MEDIUM", ["accountability", "learn", "change"], "Accountable, honest, and shows what changed."),
    ("How do you ensure knowledge is shared and not stuck with one person?", "MEDIUM", ["documentation", "pair", "review", "rotate"], "Documentation, pairing, reviews and rotation."),
    ("What would you do in your first 30 days in a new role?", "EASY", ["learn", "listen", "relationships", "quick wins"], "Learn the context, listen, build relationships, deliver a small early win."),
    ("How do you decide what to delegate and what to do yourself?", "MEDIUM", ["skills", "risk", "growth", "accountability"], "Delegates by skill, risk and growth opportunity while staying accountable."),
]

PYTHON = [
    ("What is the difference between a list and a tuple in Python, and when would you choose each?", "EASY", ["mutable", "immutable", "tuple", "list", "hashable"], "Lists are mutable; tuples are immutable and hashable when their items are. Use tuples for fixed records and dictionary keys, lists for changing collections."),
    ("Explain *args and **kwargs, and how a mutable default argument can cause bugs.", "EASY", ["positional", "keyword", "default", "mutable"], "*args collects extra positional arguments, **kwargs keyword arguments. A mutable default is created once and shared across calls, so use None and create inside."),
    ("Explain how Python's reference counting and garbage collector manage memory.", "MEDIUM", ["reference", "count", "cycle", "garbage", "collector"], "CPython frees objects when their reference count reaches zero; a cyclic garbage collector handles reference cycles."),
    ("What are decorators in Python? Show a realistic use case.", "MEDIUM", ["function", "wrapper", "decorator", "closure", "logging"], "A decorator wraps a function to add behaviour such as logging, caching or auth, using closures and functools.wraps."),
    ("Explain the difference between a generator and a list comprehension, and when generators are better.", "MEDIUM", ["lazy", "memory", "yield", "iterator"], "Generators yield lazily one item at a time, saving memory for large or streaming data; list comprehensions build the whole list."),
    ("How would you structure and test a Python module so it is easy to maintain?", "MEDIUM", ["pytest", "fixtures", "unit", "mock", "structure"], "Small functions, clear modules, type hints, unit tests with pytest fixtures and mocks for external calls."),
    ("What is the GIL and how does it affect multithreading in CPython?", "HARD", ["global", "interpreter", "lock", "thread", "multiprocessing", "io"], "The GIL lets one thread run Python bytecode at a time, so CPU-bound threads do not run in parallel; use multiprocessing, while threads still help I/O-bound work."),
    ("Compare asyncio, threads and multiprocessing. Which would you use for an I/O-heavy API client and why?", "HARD", ["asyncio", "event", "loop", "await", "thread", "process", "io"], "asyncio handles many concurrent I/O waits cheaply with an event loop; threads are simpler for blocking libraries; multiprocessing is for CPU-bound work."),
]
DJANGO = [
    ("Explain Django's request and response lifecycle, including middleware.", "MEDIUM", ["middleware", "url", "view", "template", "response"], "Request passes through middleware, URL routing, the view, optional template rendering and back through middleware as a response."),
    ("What is the N+1 query problem in the Django ORM and how do select_related and prefetch_related fix it?", "MEDIUM", ["select_related", "prefetch_related", "query", "join"], "Looping over objects and touching a relation runs one query per row. select_related joins single-valued relations, prefetch_related batches multi-valued ones."),
    ("How do Django migrations work, and how do you handle a migration conflict in a team?", "MEDIUM", ["migration", "makemigrations", "dependency", "merge"], "makemigrations records model changes as dependency-ordered files; conflicting leaf nodes are resolved with a merge migration or by rebasing."),
    ("How does Django REST Framework handle authentication and permissions, and how would you add JWT?", "MEDIUM", ["authentication", "permission", "token", "jwt", "serializer"], "Authentication classes identify the user, permission classes authorise; add Simple JWT as an authentication class and protect views with permissions."),
    ("How would you design caching for a read-heavy Django endpoint, and how do you invalidate it?", "HARD", ["cache", "redis", "invalidate", "ttl", "key"], "Cache serialized responses in Redis with well-designed keys and TTLs; invalidate on writes via signals or versioned keys."),
    ("What security protections does Django provide by default, and what must a developer still do?", "HARD", ["csrf", "xss", "sql", "injection", "secret", "https"], "Django mitigates CSRF, XSS and SQL injection; developers must protect secrets, enforce HTTPS, validate uploads and write correct permissions."),
]
SQL = [
    ("Explain the difference between INNER JOIN, LEFT JOIN and FULL OUTER JOIN with an example.", "EASY", ["inner", "left", "null", "match", "rows"], "INNER returns matching rows only, LEFT keeps all left rows with NULLs where there is no match, FULL keeps unmatched rows from both sides."),
    ("What is an index, how does it speed up queries, and what does it cost?", "MEDIUM", ["index", "btree", "scan", "write", "storage"], "An index such as a B-tree lets the database avoid a full scan, at the cost of slower writes and extra storage."),
    ("Explain ACID properties and give an example where transactions matter.", "MEDIUM", ["atomic", "consistent", "isolation", "durability", "rollback"], "Atomicity, consistency, isolation, durability; for example a bank transfer must debit and credit together or roll back."),
    ("What is normalisation, and when would you deliberately denormalise?", "MEDIUM", ["normal", "redundancy", "join", "read", "denormalise"], "Normalisation removes redundancy; denormalise for read-heavy reporting where joins are costly, accepting duplication."),
    ("How would you find and fix a slow SQL query?", "HARD", ["explain", "index", "plan", "scan", "statistics", "rewrite"], "Use EXPLAIN to read the plan, find scans and bad joins, add or adjust indexes, refresh statistics and rewrite the query."),
    ("Explain window functions and give a use case such as ranking or running totals.", "HARD", ["partition", "over", "rank", "row_number", "running"], "Window functions compute across related rows without collapsing them, using OVER with PARTITION BY and ORDER BY, e.g. RANK or running totals."),
]
REACT = [
    ("What is the virtual DOM and how does React use it to update the UI efficiently?", "EASY", ["virtual", "dom", "diff", "reconcile", "render"], "React renders to a lightweight tree, diffs it against the previous one and applies minimal real DOM changes."),
    ("Explain useEffect, its dependency array and common mistakes such as stale closures or missing cleanup.", "MEDIUM", ["effect", "dependency", "cleanup", "closure", "render"], "useEffect runs side effects after render when dependencies change; wrong dependencies cause stale values, and subscriptions need cleanup."),
    ("How do you manage state in a growing React app? Compare local state, context and an external store.", "MEDIUM", ["state", "context", "redux", "props", "scope"], "Keep state as local as possible, use context for low-frequency shared data and a store for complex, frequently changing global state."),
    ("How would you handle authentication tokens and protected routes in a React single page app?", "MEDIUM", ["token", "route", "storage", "interceptor", "refresh"], "Keep access tokens in memory, handle refresh in an HTTP interceptor, guard routes by auth state and rely on server-side enforcement."),
    ("When would you use useMemo, useCallback or React.memo, and when do they hurt?", "HARD", ["memo", "render", "reference", "cost", "profile"], "Use them to avoid expensive recalculations or re-renders of memoised children when references matter; otherwise they add cost and complexity, so profile first."),
]
JAVA = [
    ("Explain the difference between an abstract class and an interface in Java.", "EASY", ["abstract", "interface", "default", "inheritance"], "A class can extend one abstract class (with state) but implement many interfaces; interfaces define contracts and can have default methods."),
    ("How does HashMap work internally, and what happens on a hash collision?", "MEDIUM", ["hash", "bucket", "collision", "equals", "resize"], "Keys are hashed to buckets; collisions are chained (or treeified) and resolved with equals; the table resizes on load factor."),
    ("Explain how the Java memory model relates to heap, stack and garbage collection.", "HARD", ["heap", "stack", "garbage", "generation", "reference"], "Objects live on the heap, locals and frames on the stack; generational GC reclaims unreachable objects."),
    ("How do you make a class thread-safe? Compare synchronized, volatile and java.util.concurrent.", "HARD", ["synchronized", "volatile", "atomic", "lock", "concurrent"], "synchronized gives mutual exclusion, volatile visibility, and java.util.concurrent offers atomics, locks and thread-safe collections."),
]
DEVOPS = [
    ("Explain the difference between a Docker image and a container, and how layers and caching work.", "EASY", ["image", "container", "layer", "cache"], "An image is a read-only layered template; a container is a running instance. Layer caching speeds builds when earlier layers do not change."),
    ("Describe a CI/CD pipeline you would build for a web service, including testing and rollback.", "MEDIUM", ["build", "test", "deploy", "rollback", "pipeline"], "Build, run tests and scans, deploy to staging then production with health checks and an automated rollback path."),
    ("How do you monitor a production system and decide what to alert on?", "MEDIUM", ["metrics", "logs", "alert", "latency", "slo"], "Collect metrics, logs and traces; alert on user-visible symptoms tied to SLOs such as latency and error rate."),
    ("How does Kubernetes keep an application available when a node or pod fails?", "HARD", ["pod", "replica", "deployment", "probe", "schedule"], "Deployments keep the desired replicas, probes detect unhealthy pods and the scheduler places replacements on healthy nodes."),
]
TESTER = [
    ("What is the difference between verification and validation, and between smoke, sanity and regression testing?", "EASY", ["verification", "validation", "smoke", "regression"], "Verification checks we built it right, validation that we built the right thing; smoke is a quick build check, sanity a narrow check, regression re-tests existing behaviour."),
    ("How do you design test cases for a login page? Include negative and boundary cases.", "MEDIUM", ["valid", "invalid", "boundary", "lockout", "security"], "Valid and invalid credentials, empty fields, length boundaries, lockout, injection attempts and session handling."),
    ("When would you automate a test and when would you keep it manual?", "MEDIUM", ["repeat", "stable", "roi", "exploratory"], "Automate stable, repetitive, high-value checks; keep exploratory, one-off or rapidly changing areas manual."),
    ("How would you test a REST API, and what would you check beyond the status code?", "MEDIUM", ["status", "schema", "auth", "boundary", "idempotent"], "Check status, response schema, auth, validation, boundaries, idempotency and error handling."),
]
ANALYST = [
    ("How do you clean a messy dataset before analysis? Give the steps.", "EASY", ["missing", "duplicate", "outlier", "type", "validate"], "Inspect, fix types, handle missing values and duplicates, check outliers and validate against sources."),
    ("Explain mean, median and mode, and when the mean misleads.", "EASY", ["outlier", "skew", "median", "distribution"], "The mean is distorted by outliers and skew, so use the median for skewed data."),
    ("How would you decide which chart or dashboard to build for a business stakeholder?", "MEDIUM", ["audience", "question", "trend", "comparison", "kpi"], "Start from the stakeholder's question, pick the chart that shows trend or comparison clearly, and focus on a few KPIs."),
    ("Explain correlation versus causation and how you would test a causal claim.", "HARD", ["confound", "experiment", "a/b", "correlation"], "Correlation does not imply causation; control for confounders and use randomised experiments such as A/B tests."),
]
NON_IT_TECH = {
    "Content Moderator": [
        ("How do you apply a content policy consistently when a post is in a grey area?", "MEDIUM", ["policy", "context", "consistent", "escalate"], "Re-read the policy, consider context, compare with precedent, document the decision and escalate if unclear."),
        ("A reported post is borderline hate speech but could be satire. Walk through your decision.", "HARD", ["context", "intent", "policy", "escalate", "document"], "Assess context and intent against policy, avoid personal bias, escalate edge cases and document reasoning."),
        ("How do you protect your own wellbeing when reviewing disturbing content?", "EASY", ["breaks", "support", "boundaries", "resilience"], "Take breaks, use support services, set boundaries and debrief."),
    ],
    "HR Executive": [
        ("Walk me through your end-to-end recruitment process for a mid-level role.", "MEDIUM", ["sourcing", "screening", "interview", "offer", "onboarding"], "Define the role, source, screen, interview with structured criteria, offer and onboard."),
        ("An employee raises a harassment complaint. What are your steps?", "HARD", ["confidential", "investigate", "document", "policy", "fair"], "Take it seriously, keep it confidential, follow policy, investigate fairly, document and follow up."),
        ("What should be covered in an effective onboarding programme?", "EASY", ["orientation", "paperwork", "training", "buddy", "checkins"], "Paperwork, orientation, role training, a buddy and regular check-ins."),
    ],
    "Sales Executive": [
        ("How do you qualify a lead before investing time in it?", "EASY", ["budget", "authority", "need", "timeline"], "Check budget, decision authority, need and timeline."),
        ("A prospect says your price is too high. How do you respond?", "MEDIUM", ["value", "listen", "objection", "negotiate"], "Listen, clarify the concern, reinforce value, explore options and negotiate without discounting too early."),
        ("Describe how you build and manage a pipeline to hit a quarterly target.", "HARD", ["pipeline", "stages", "forecast", "conversion", "follow-up"], "Work backwards from the target using conversion rates, keep stages clean, follow up and forecast honestly."),
    ],
    "Customer Support Executive": [
        ("A customer is angry about a repeated issue. How do you handle the conversation?", "MEDIUM", ["empathy", "listen", "apologise", "resolve", "follow-up"], "Listen, empathise, apologise, own the fix, give a timeline and follow up."),
        ("How do you decide when to escalate a ticket?", "MEDIUM", ["severity", "sla", "escalate", "document"], "Escalate based on severity, SLA risk and ability to resolve, with clear documentation."),
        ("How do you write a support reply that is clear and reduces repeat contacts?", "EASY", ["clear", "steps", "tone", "confirm"], "Friendly clear tone, numbered steps and a check that the issue is resolved."),
    ],
    "Accountant": [
        ("Explain the difference between accrual and cash accounting with an example.", "EASY", ["accrual", "cash", "revenue", "recognised"], "Accrual recognises revenue and expense when earned or incurred; cash when money moves."),
        ("How do you perform a bank reconciliation and handle unmatched items?", "MEDIUM", ["statement", "ledger", "difference", "timing", "adjust"], "Compare statement to ledger, identify timing differences and errors, adjust entries and investigate the rest."),
        ("What are the main steps and controls for a month-end close?", "HARD", ["accruals", "reconcile", "review", "controls", "report"], "Post accruals, reconcile accounts, review variances, apply controls and report."),
    ],
    "Digital Marketing Executive": [
        ("How would you plan an SEO strategy for a new website?", "MEDIUM", ["keyword", "content", "technical", "backlinks", "measure"], "Keyword research, technical foundations, quality content, links and measurement."),
        ("How do you decide the budget split between paid search and social campaigns?", "MEDIUM", ["goal", "cpa", "roas", "test", "audience"], "Start from goals and target CPA or ROAS, test small, then shift budget to what performs."),
        ("Explain how you would run and read an A/B test for an email campaign.", "HARD", ["hypothesis", "sample", "significance", "metric"], "Form a hypothesis, split randomly with enough sample, pick one metric and check significance."),
    ],
    "Operations Executive": [
        ("How do you identify and fix a bottleneck in an operational process?", "MEDIUM", ["process", "data", "root", "improve", "measure"], "Map the process, find the constraint with data, fix the root cause and measure."),
        ("How do you manage vendors who repeatedly miss delivery dates?", "MEDIUM", ["sla", "communicate", "escalate", "alternate"], "Review the SLA, communicate the impact, escalate and line up alternates."),
        ("Which KPIs would you track for a warehouse or logistics operation and why?", "EASY", ["on-time", "accuracy", "cost", "turnaround"], "On-time delivery, order accuracy, cost per order and turnaround time."),
    ],
    "Mapping/GIS Analyst": [
        ("Explain coordinate reference systems and why projection choice matters.", "MEDIUM", ["crs", "projection", "datum", "distortion", "epsg"], "A CRS defines how coordinates map to Earth; projections distort area, distance or shape, so choose for the task."),
        ("How do you check and improve the quality of spatial data before mapping?", "MEDIUM", ["topology", "accuracy", "attribute", "validate"], "Check topology, positional accuracy and attributes, then validate against trusted sources."),
        ("Compare raster and vector data and when you would use each.", "EASY", ["raster", "vector", "pixel", "features", "scale"], "Raster is gridded continuous data; vector is points, lines and polygons for discrete features."),
    ],
}
ROLE_TECH = {
    "Python Developer": PYTHON, "Django Developer": PYTHON[:4] + DJANGO, "Backend Developer": PYTHON[:4] + DJANGO[:3] + SQL[:3],
    "Full Stack Developer": REACT + PYTHON[:3] + SQL[:2], "React Developer": REACT, "Java Developer": JAVA,
    "Data Analyst": ANALYST + SQL, "Software Tester": TESTER, "DevOps Engineer": DEVOPS, "Database Developer": SQL,
}

SCENARIOS = {
    "Content Moderator": [
        ("Scenario: A user reports a post showing a violent news clip with no commentary. Policy allows news content but bans glorification. Explain step by step how you would review and decide.", ["policy", "context", "news", "glorification", "decision", "document"]),
        ("Scenario: You see a sudden spike of near-identical posts from brand-new accounts. What do you check, and what actions do you take?", ["spam", "coordinated", "accounts", "pattern", "escalate"]),
        ("Scenario: Your queue has 200 items and your SLA is two hours. How do you organise the work while keeping accuracy high?", ["prioritise", "severity", "quality", "sample", "escalate"]),
    ],
    "HR Executive": [
        ("Scenario: A manager wants to hire a friend without an interview. What do you do?", ["policy", "fair", "process", "document", "escalate"]),
        ("Scenario: Two interview panelists strongly disagree about a candidate. How do you reach a decision?", ["criteria", "evidence", "scorecard", "discuss", "decide"]),
        ("Scenario: Payroll shows an overpayment to an employee. Describe how you handle it.", ["verify", "communicate", "policy", "recover", "document"]),
    ],
    "Sales Executive": [
        ("Scenario: A large prospect has gone silent after a good demo. Plan your follow-up over the next two weeks.", ["follow-up", "value", "stakeholder", "deadline", "next"]),
        ("Scenario: A customer wants a discount you cannot approve. Walk through your response.", ["listen", "value", "escalate", "alternatives", "approval"]),
        ("Scenario: You are 30% behind target with three weeks left in the quarter. What do you do?", ["pipeline", "prioritise", "close", "forecast", "support"]),
    ],
    "Customer Support Executive": [
        ("Scenario: A customer has contacted you three times about the same billing error. Write how you would handle the next contact.", ["apologise", "ownership", "resolve", "follow-up", "timeline"]),
        ("Scenario: Many customers report the same outage. How do you communicate and manage tickets?", ["update", "template", "escalate", "status", "prioritise"]),
        ("Scenario: A customer asks for a refund outside the policy window. What do you do?", ["policy", "empathy", "escalate", "alternative", "document"]),
    ],
    "Accountant": [
        ("Scenario: The bank balance does not match the ledger by 12,500 at month-end. Explain how you investigate.", ["reconcile", "timing", "transposition", "duplicate", "adjust"]),
        ("Scenario: A vendor invoice arrives without a purchase order. How do you proceed?", ["verify", "approval", "order", "controls", "record"]),
        ("Scenario: GST filing is due tomorrow and you find a mismatch in input credit. What do you do?", ["reconcile", "invoices", "supplier", "file", "rectify"]),
    ],
    "Digital Marketing Executive": [
        ("Scenario: Your campaign has high clicks but almost no conversions. Diagnose it step by step.", ["landing", "audience", "tracking", "offer", "test"]),
        ("Scenario: Organic traffic dropped 30% after a site update. What do you check?", ["index", "redirect", "ranking", "technical", "analytics"]),
        ("Scenario: You have a small budget to launch a product. Describe your channel plan and how you will measure it.", ["channel", "audience", "budget", "kpi", "test"]),
    ],
    "Operations Executive": [
        ("Scenario: A key supplier is delayed by a week. What do you do to protect delivery commitments?", ["communicate", "alternate", "prioritise", "customer", "risk"]),
        ("Scenario: Inventory counts differ from the system by 8%. Describe the investigation and fixes.", ["audit", "process", "root", "controls", "adjust"]),
        ("Scenario: You must cut process time by 15% without adding staff. Outline your approach.", ["map", "bottleneck", "automate", "measure", "pilot"]),
    ],
    "Mapping/GIS Analyst": [
        ("Scenario: Two datasets do not overlay correctly on the map. How do you find and fix the problem?", ["crs", "projection", "datum", "reproject", "verify"]),
        ("Scenario: A client needs a map showing flood risk by neighbourhood. Describe your data, method and map design.", ["elevation", "rainfall", "overlay", "classification", "legend"]),
        ("Scenario: Address points fail to geocode for 15% of records. What do you do?", ["clean", "standardise", "locator", "manual", "accuracy"]),
    ],
}

MCQ_IT = [
    ("What does the HTTP status code 404 mean?", ["Server error", "Resource not found", "Unauthorized", "Redirect"], "b", "EASY", "404 means the requested resource was not found."),
    ("Which SQL clause filters groups after aggregation?", ["WHERE", "HAVING", "ORDER BY", "LIMIT"], "b", "EASY", "HAVING filters aggregated groups; WHERE filters rows before grouping."),
    ("In Python, which of these types is immutable?", ["list", "dict", "tuple", "set"], "c", "EASY", "Tuples are immutable."),
    ("What is the time complexity of binary search on a sorted array?", ["O(n)", "O(log n)", "O(n log n)", "O(1)"], "b", "EASY", "Each step halves the search space."),
    ("Which Git command creates a new branch and switches to it?", ["git branch -d x", "git checkout -b x", "git merge x", "git stash x"], "b", "EASY", "git checkout -b (or git switch -c) creates and switches."),
    ("Which HTTP method is defined as idempotent?", ["POST", "PUT", "CONNECT only", "None of them"], "b", "MEDIUM", "PUT replaces a resource, so repeating it has the same effect."),
    ("In React, which hook stores local state inside a function component?", ["useRef only", "useState", "useServer", "useRoute"], "b", "EASY", "useState holds component state."),
    ("Which SQL statement adds a new row to a table?", ["INSERT INTO", "ADD ROW", "APPEND", "PUT"], "a", "EASY", "INSERT INTO adds rows."),
    ("What does CSRF protection defend against?", ["Slow queries", "Forged requests sent from another site using your session", "Weak passwords", "Large uploads"], "b", "MEDIUM", "CSRF tokens stop other sites from making authenticated requests on a user's behalf."),
    ("Which data structure uses first-in, first-out order?", ["Stack", "Queue", "Tree", "Heap"], "b", "EASY", "A queue is FIFO."),
    ("What does Docker use on Linux to isolate processes?", ["A hypervisor only", "Namespaces and cgroups", "Virtual disks only", "The BIOS"], "b", "HARD", "Namespaces isolate views of resources and cgroups limit them."),
    ("What is the average time complexity of a hash table lookup?", ["O(n)", "O(log n)", "O(1)", "O(n^2)"], "c", "MEDIUM", "Hashing gives constant-time average lookup."),
]
MCQ_NON_IT = [
    ("What is the best first step when a customer reports a problem?", ["Tell them it is their fault", "Listen and acknowledge the issue", "Transfer immediately", "Ask them to call later"], "b", "EASY", "Listening and acknowledging builds trust and clarifies the issue."),
    ("What does prioritisation mean when you have several tasks?", ["Doing the easiest first always", "Ordering work by impact and urgency", "Doing tasks randomly", "Delaying everything"], "b", "EASY", "Prioritising orders work by impact and urgency."),
    ("You notice an error in a report you already submitted. What should you do?", ["Hope nobody notices", "Inform the stakeholder and correct it promptly", "Delete the report", "Blame a colleague"], "b", "EASY", "Own the mistake and correct it quickly."),
    ("Which is the most professional way to disagree with a colleague in a meeting?", ["Interrupt them", "Explain your reasoning respectfully with evidence", "Stay silent and complain later", "Ignore the decision"], "b", "MEDIUM", "Respectful, evidence-based disagreement."),
    ("What is a KPI?", ["A key performance indicator that measures progress toward a goal", "A type of contract", "A tax form", "A software licence"], "a", "EASY", "KPI means key performance indicator."),
    ("Confidential customer data should be shared with...", ["Anyone who asks", "Only people who are authorised and need it", "Friends", "Social media"], "b", "EASY", "Share on a need-to-know, authorised basis."),
]

def _fizzbuzz(n):
    return "\n".join("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i)
                     for i in range(1, n + 1))

CODING = [
    ("Read two integers a and b from one line of input (separated by a space) and print their sum.", "EASY",
     [("3 4", "7", False), ("-5 12", "7", False), ("0 0", "0", True), ("100000 250000", "350000", True)]),
    ("Read a string from input and print it reversed.", "EASY",
     [("hello", "olleh", False), ("a", "a", False), ("Python 3", "3 nohtyP", True)]),
    ("Read an integer n and print the numbers from 1 to n, one per line, but print Fizz for multiples of 3, Buzz for multiples of 5 and FizzBuzz for multiples of both.", "MEDIUM",
     [("5", _fizzbuzz(5), False), ("15", _fizzbuzz(15), True), ("1", "1", True)]),
    ("Read one word and print YES if it is a palindrome (ignoring case), otherwise print NO.", "EASY",
     [("Level", "YES", False), ("hello", "NO", False), ("Racecar", "YES", True), ("ab", "NO", True)]),
    ("The first line contains n, the second line contains n integers separated by spaces. Print the largest value.", "EASY",
     [("5\n3 9 2 7 1", "9", False), ("3\n-4 -2 -9", "-2", False), ("1\n42", "42", True)]),
    ("Read an integer n (0 <= n <= 20) and print n factorial.", "MEDIUM",
     [("5", "120", False), ("0", "1", False), ("10", "3628800", True), ("20", "2432902008176640000", True)]),
    ("Read a sentence and print how many vowels (a, e, i, o, u, in either case) it contains.", "MEDIUM",
     [("Hello World", "3", False), ("xyz", "0", False), ("AEIOU aeiou", "10", True)]),
    ("The first line contains n, the second line n integers. Print the sum of the even numbers (0 if there are none).", "MEDIUM",
     [("5\n1 2 3 4 5", "6", False), ("3\n1 3 5", "0", False), ("4\n10 20 30 41", "60", True)]),
]
