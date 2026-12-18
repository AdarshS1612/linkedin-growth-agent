/* Demo backend for the GitHub Pages preview.
 * Intercepts the dashboard's /api/* calls and answers them from sample data kept
 * in localStorage. Nothing is sent anywhere: no LinkedIn, no Claude. */
(() => {
  const KEY = "lg-demo-v3";
  const H = 3600e3, D = 24 * H, now = Date.now();
  const iso = t => new Date(t).toISOString().replace(/\.\d{3}Z$/, "+00:00");
  // Next weekday slot at 09:00 IST (03:30 UTC), n slots ahead
  const slot = n => { const d = new Date(); d.setUTCHours(3, 30, 0, 0); let k = 0;
    while (true) { d.setUTCDate(d.getUTCDate() + 1); if ([2, 3, 4].includes(d.getUTCDay()) && k++ === n) return iso(d); } };

  const CONFIG = `profile:
  name: "Demo User"
  headline: "Software engineer who builds products people use"
  expertise: ["Full stack development", "AI agents", "Product building"]
  voice: >
    Practical, first-person, no corporate fluff. Short paragraphs.
    Shares real lessons from hands-on work.

goals:
  primary: "Find a problem worth building for, and the people to build it with"

icp:
  titles: ["Founder", "Agency owner", "Head of Operations"]
  industries: ["Agencies", "SMBs", "SaaS"]
  regions: ["India", "Global"]
  pain_points: ["Manual work between tools", "Data scattered across apps"]
  offer: "15-minute chat about your workflow"

content:
  pillars: ["Building in public", "Problems I'm exploring", "How-to tips", "Lessons from shipping"]
  posts_per_week: 3
  posting_days: ["Tue", "Wed", "Thu"]
  posting_time: "09:00"
  timezone: "Asia/Kolkata"
`;

  const seed = () => ({
    nextPost: 7, nextLead: 11, runs: {},
    autopublish: { enabled: true, last_check: iso(now - 4 * 60e3), last_results: [] },
    config: CONFIG,
    posts: [
      { id: 1, status: "draft", pillar: "Building in public", hook_type: "story", scheduled_for: slot(0),
        text: "I read 300 posts where people complained about their tools.\n\nNot to build something. To find out what's actually worth building.\n\nThe pattern that kept coming up: small teams paying people to copy data between apps.\n\nOne agency owner pays [AMOUNT] a month for exactly that.\n\nThis week I'm talking to 5 of them before I write a single line of code.\n\nWhat's the most annoying copy-paste job in your week?\n\n#BuildInPublic #Startups",
        rationale: "Building-in-public story; invites people with the problem to self-identify in the comments." },
      { id: 2, status: "draft", pillar: "Problems I'm exploring", hook_type: "contrarian", scheduled_for: slot(1),
        text: "Unpopular opinion: most side projects fail before the first line of code.\n\nThey fail at \"what should I build?\"\n\nSo I built a tool that reads Hacker News, Reddit and GitHub for people describing real problems, and ranks them by how much it hurts and whether anyone would pay.\n\nThe top problem this week surprised me.\n\nWant me to share the list?\n\n#Entrepreneurship #AI",
        rationale: "Contrarian hook plus an offer to share the list drives comments and DMs from builders." },
      { id: 3, status: "approved", pillar: "How-to tips", hook_type: "how-to", scheduled_for: slot(2),
        text: "How to tell if your AI pilot will survive production, in 4 questions:\n\n→ Who gets paged when it's wrong?\n→ What does it cost per 1,000 requests?\n→ Can a human override it in under a minute?\n→ What data does it see that it shouldn't?\n\nIf you can't answer all four, it's still a demo.\n\n#AI #Engineering",
        rationale: "Practical checklist; saves and reposts tend to be high for how-to posts." },
      { id: 4, status: "published", pillar: "Behind the scenes", hook_type: "story", published_at: iso(now - 6 * D), linkedin_urn: "",
        text: "I almost quit engineering in my second year.\n\nA production incident, 3am, and a senior engineer who said: \"Good. Now you'll never forget how this system works.\"\n\nHe was right.\n\nWhat's the incident that taught you the most?" },
      { id: 5, status: "published", pillar: "Lessons from real projects", hook_type: "number", published_at: iso(now - 13 * D), linkedin_urn: "",
        text: "3 things I'd do differently on our last platform migration:\n\n1. Migrate the boring customers first\n2. Freeze the catalogue for 30 days\n3. Publish a daily status page, even when nothing happened" },
      { id: 6, status: "rejected", pillar: "Industry trends", hook_type: "question", scheduled_for: null, feedback: "Too generic, needs a real example",
        text: "Is AI going to replace software engineers? Let's discuss." },
    ],
    stats: { 4: { impressions: 8420, reactions: 212, comments: 47, reposts: 9, profile_views: 63, new_followers: 41 },
             5: { impressions: 3110, reactions: 74, comments: 12, reposts: 3, profile_views: 21, new_followers: 9 } },
    signalsNew: 14,
    problems: [
      { id: 1, status: "validating", opportunity_score: 78, pain: 5, title: "Agencies re-key client data across 4+ tools every week",
        summary: "Small marketing and dev agencies copy client, project and invoice data between CRM, project tool, time tracker and invoicing by hand. Errors cause late invoices and lost billable hours.",
        who_has_it: "Agency owners and ops managers at 5-50 person agencies",
        willingness_to_pay: "Two posts mention paying a VA ~$600/month just to sync tools; one says they'd 'happily pay $100/mo to never do this again'.",
        existing_tools: "Zapier (breaks on edge cases), spreadsheets, a VA",
        validation_plan: "1. Interview 5 agency owners from the evidence threads.\n2. Ask: how many hours/week? what breaks? what have you tried?\n3. Cheap test: a landing page offering a 'two-way sync for agencies' with a waitlist, shared in r/agency.",
        evidence: [
          { id: 1, source: "reddit", community: "r/agency", engagement: 184, url: "https://www.reddit.com/r/agency/", title: "How do you keep your CRM and invoicing in sync?", author: "example_user1", author_url: "https://www.reddit.com/user/example_user1", quote: "We pay a VA $600 a month basically to copy-paste between HubSpot and Xero." },
          { id: 2, source: "hackernews", community: "Hacker News", engagement: 96, url: "https://news.ycombinator.com/", title: "Ask HN: What's the most tedious part of running an agency?", author: "example_hn", author_url: "https://news.ycombinator.com/", quote: "Every Friday is 'make the four tools agree' day." },
          { id: 3, source: "manual", community: "LinkedIn", engagement: null, url: null, title: "Post by an agency founder", author: "Agency founder", quote: "Late invoices cost us more than any client churn last year." } ] },
      { id: 2, status: "new", opportunity_score: 61, pain: 4, title: "IT teams can't see which SaaS licences are unused",
        summary: "Sysadmins at growing companies discover unused paid seats only at renewal time; tracking is manual across admin consoles.",
        who_has_it: "IT managers and sysadmins at 50-500 person companies",
        willingness_to_pay: "Mentions of 'wasting ~$20k/yr on seats nobody uses'; existing tools judged too expensive for mid-size teams.",
        existing_tools: "Spreadsheets, enterprise SaaS-management tools (too pricey)",
        validation_plan: "1. Ask 5 sysadmins for their last renewal surprise.\n2. Offer a free one-off licence audit script as a lead magnet.",
        evidence: [
          { id: 4, source: "reddit", community: "r/sysadmin", engagement: 412, url: "https://www.reddit.com/r/sysadmin/", title: "How are you tracking SaaS seats?", author: "example_admin", author_url: "https://www.reddit.com/user/example_admin", quote: "Found 40 paid seats for people who left last year." },
          { id: 5, source: "stackexchange", community: "serverfault", engagement: 23, url: "https://serverfault.com/", title: "Audit active users across Google Workspace and Slack", author: "example_se", quote: "Is there any way to get one report across all our admin consoles?" } ] },
      { id: 3, status: "new", opportunity_score: 34, pain: 2, title: "Developers want nicer changelog pages",
        summary: "Open-source maintainers ask for better-looking release notes; mostly a nice-to-have.",
        who_has_it: "OSS maintainers", willingness_to_pay: "none seen", existing_tools: "GitHub Releases, free generators",
        validation_plan: "Low priority: only revisit if paying companies show up in the evidence.",
        evidence: [ { id: 6, source: "github", community: "example/repo", engagement: 12, url: "https://github.com/", title: "Feature: prettier changelog", author: "example_dev", author_url: "https://github.com/", quote: "Would be nice to have a hosted changelog page." } ] },
    ],
    kit: {
      headline: { updated_at: iso(now - D), content: "1) Full Stack Engineer | AI-native apps: LLM agents, MCP servers, React + Python | Built an open-source LinkedIn growth agent\n2) Full Stack Engineer building AI-native products · TypeScript, React, Node, Python, FastAPI · Claude API & MCP\n3) Full Stack + AI Engineer | I ship LLM-powered features end to end: agents, tools, dashboards" },
      about: { updated_at: iso(now - D), content: "I build AI-native software end to end: the agent, the tools it calls, the API behind them and the UI people actually use.\n\nRecently I built an open-source LinkedIn growth agent: a Claude-powered agent that drafts content and scores leads, an MCP server so it can be driven from chat, and a FastAPI + vanilla-JS dashboard with a human-approval queue.\n\nStack: TypeScript, React, Node.js, Python, FastAPI, PostgreSQL/SQLite, Docker, Claude API, MCP.\n\nAt [CURRENT COMPANY] I [ONE-LINE IMPACT WITH A NUMBER].\n\nOpen to Full Stack Engineer, AI Engineer and Founding Engineer roles (remote or hybrid).\nDMs open." },
      experience: { updated_at: iso(now - D), content: "LinkedIn Growth Agent (open source)\n• Built a Claude tool-use agent that plans posts, scores leads against an ICP and learns from engagement data\n• Shipped an MCP server (15+ tools) so the whole workflow can be run from Claude chat\n• Designed a FastAPI dashboard with an approval queue, CSRF/host checks and a background publisher\n\n[CURRENT ROLE]\n• [Action + tech + measurable result]\n• [Action + tech + measurable result]" },
      skills: { updated_at: iso(now - D), content: "Pin first: Full-Stack Development · Large Language Models (LLM) · React.js · Python · TypeScript\n\nAlso add: Node.js, FastAPI, REST APIs, PostgreSQL, SQLite, Docker, AI Agents, Prompt Engineering, Model Context Protocol (MCP), Anthropic Claude, Tool Calling, JavaScript, HTML, CSS, Git, System Design, API Design" },
      settings: { updated_at: iso(now - D), content: "☐ Open to Work → Recruiters only → titles: Full Stack Engineer, AI Engineer, Founding Engineer, Software Engineer (AI/LLM)\n☐ Locations: Pune, Bengaluru, Remote · Work types: Remote, Hybrid, On-site\n☐ Custom URL: linkedin.com/in/<your-name>\n☐ Featured: pin the GitHub repo + live demo\n☐ Ask 2 colleagues for recommendations (template below)" },
    },
    learnings: [
      { id: 1, created_at: iso(now - 2 * D), text: "Personal story hooks got 2.7x the impressions of list posts (#4 vs #5); keep one story per week." },
      { id: 2, created_at: iso(now - 2 * D), text: "Posts ending with a specific experience question got 4x more comments than ones without." },
    ],
    leads: [
      { id: 1, type: "customer", name: "Priya Nair", title: "Founder", company: "Brightpixel Agency", location: "Bengaluru", profile_url: "https://www.linkedin.com/in/example-1",
        status: "scored", score: 92, score_reason: "Runs a 20-person agency; posted about syncing client data by hand, which is problem #1.",
        outreach_note: "Hi Priya, your post about moving client data between tools stuck with me. I'm researching exactly that problem (not selling anything) and would love to connect.",
        followup_msg: "Thanks for connecting, Priya! Would you be up for a 15-minute chat about how your team handles it today?" },
      { id: 2, name: "Omar Haddad", title: "Head of Operations", company: "Shiplane", location: "Dubai", profile_url: "https://www.linkedin.com/in/example-2",
        status: "scored", score: 81, score_reason: "Ops lead at a growing startup; complained about SaaS seat waste (problem #2).",
        outreach_note: "Hi Omar, saw your comment about paying for seats nobody uses. I'm digging into that problem and would value your take. Happy to connect!",
        followup_msg: "Appreciate the connect, Omar. Roughly how many tools does your team pay for today?" },
      { id: 3, name: "Sara Lind", type: "mentor", title: "Second-time founder", company: "Formly (acquired)", location: "Stockholm", profile_url: "https://www.linkedin.com/in/example-3",
        status: "scored", score: 68, score_reason: "Built and sold a B2B SaaS; writes about customer discovery.",
        outreach_note: "Hi Sara, your post on doing 50 customer interviews before building changed how I'm approaching my first product. Would love to connect.",
        followup_msg: "Thanks Sara! One question if you have a minute: how did you know when you'd heard enough to start building?" },
      { id: 9, type: "investor", name: "Meera Kapoor", title: "Partner", company: "Example Seed Fund", location: "Bengaluru", profile_url: "https://www.linkedin.com/in/example-9",
        status: "scored", score: 72, score_reason: "Invests in pre-seed B2B SaaS in India; fits once there's a validated problem.",
        outreach_note: "Hi Meera, I'm validating a sync tool for agencies (8 interviews so far, 3 asked for early access). Would value 10 minutes of your view on the market.",
        followup_msg: "Thanks for connecting! Happy to share the one-page summary of what agency owners told me." },
      { id: 10, type: "recruiter", name: "Karan Shah", title: "Technical Recruiter", company: "Example AI Startup", location: "Remote", profile_url: "https://www.linkedin.com/in/example-10",
        status: "scored", score: 80, score_reason: "Recruits full stack + AI engineers at an AI-native startup.",
        outreach_note: "Hi Karan, I'm a full stack engineer building AI-native products (Claude agents, MCP, React/Python). Open to roles like the ones you hire for; happy to connect.",
        followup_msg: "Thanks Karan! Here's a 2-minute demo of an agent I built end to end: <repo link>. Open to remote/hybrid full stack + AI roles." },
      { id: 4, name: "Arjun Mehta", title: "Founder", company: "Kitebase", location: "Pune", status: "sent", score: 77, score_reason: "Early-stage founder with the same problem." },
      { id: 5, name: "Lena Brooks", title: "CTO", company: "CloudCart (SaaS)", location: "London", status: "replied", score: 85, score_reason: "SaaS CTO, strong fit." },
      { id: 6, type: "design-partner", name: "Rahul Verma", title: "Agency owner", company: "Northwind Studio", location: "Delhi", status: "meeting", score: 90, score_reason: "Agency owner, wants to be a design partner." },
      { id: 7, name: "Neha Joshi", title: "Operations Manager", company: "Craftline Agency", location: "Mumbai", profile_url: "https://www.linkedin.com/in/example-7", status: "new" },
      { id: 8, name: "Tom Becker", title: "Student", company: "TU Berlin", location: "Berlin", status: "new" },
    ],
  });

  let S = JSON.parse(localStorage.getItem(KEY) || "null") || seed();
  const save = () => localStorage.setItem(KEY, JSON.stringify(S));
  save();

  const ok = d => new Response(JSON.stringify(d), { status: 200, headers: { "Content-Type": "application/json" } });
  const fail = (msg, code = 400) => new Response(JSON.stringify({ detail: msg }), { status: code, headers: { "Content-Type": "application/json" } });
  const findPost = id => S.posts.find(p => p.id === +id);
  const findLead = id => S.leads.find(l => l.id === +id);
  const counts = (arr) => arr.reduce((a, x) => (a[x.status] = (a[x.status] || 0) + 1, a), {});

  // Publishing a due approved post, as the real auto-publisher would
  const tick = () => { S.posts.forEach(p => { if (p.status === "approved" && p.scheduled_for && new Date(p.scheduled_for) <= new Date()) {
    p.status = "published"; p.published_at = iso(Date.now()); p.linkedin_urn = ""; } }); };

  const AGENT = {
    content: () => ({ lines: ["Reading learnings and performance…", "  → get_learnings", "  → get_performance", "  → list_posts",
      "Story hooks are winning (2.7x impressions). Planning 1 story, 1 how-to, 1 trend post.", "  → queue_post", "  → queue_post", "  → queue_post",
      "Queued 3 drafts for next week. Review them in the Posts tab."],
      done: () => [
        ["The best architecture decision I made last year was saying no.\n\nA vendor offered us a \"complete platform\". We picked three small tools instead.\n\nTwelve months later, we've swapped one of them twice, and nobody noticed.\n\nWhat's a \"no\" you're glad you said?", "Behind the scenes", "story"],
        ["5 questions I ask before building anything:\n\n→ Who has this problem, by name?\n→ How do they solve it today?\n→ What does that cost them?\n→ Have they tried to fix it?\n→ Would they pay me before it exists?\n\nIf I can't answer 3, I don't build.", "How-to tips", "number"],
        ["Everyone's talking about AI agents.\n\nHere's the one I actually use every day: [YOUR EXAMPLE].\n\nThe pattern that works: narrow job, human approval, clear undo.", "Lessons from shipping", "observation"],
      ].forEach(([text, pillar, hook_type], i) => S.posts.push({ id: S.nextPost++, status: "draft", text, pillar, hook_type,
        scheduled_for: slot(3 + i), rationale: "Generated by the demo agent." })) }),
    leads: () => ({ lines: ["  → list_leads", "Neha Joshi: ops manager at an agency with the sync problem → 64", "  → update_lead",
      "Tom Becker: Student, matches a disqualifier → skip", "  → update_lead", "  → list_leads", "No new leads left. 1 qualified, 1 skipped. Contact Neha from the Outreach tab."],
      done: () => S.leads.forEach(l => { if (l.status !== "new") return;
        if (/student/i.test(l.title)) Object.assign(l, { status: "skipped", score: 5, score_reason: "Student: disqualifier." });
        else Object.assign(l, { status: "scored", score: 64, score_reason: "Agency ops manager; has problem #1 but isn't the buyer.",
          outreach_note: `Hi ${l.name.split(" ")[0]}, I liked your post about juggling client tools. I'm researching that exact problem and would love to connect.`,
          followup_msg: "Thanks for connecting! What's your team's biggest bottleneck right now?" }); }) }),
    collect: () => ({ lines: ["  Hacker News: 6 new posts", "  Reddit: 9 new posts", "  Stack Exchange: 3 new posts", "  GitHub: 4 new posts",
      "Collected 22 new posts. 36 waiting for analysis."], done: () => { S.signalsNew += 22; } }),
    discover: () => ({ lines: ["Collecting posts from enabled sources…", "  Hacker News: 3 new posts", "  Reddit: 5 new posts", "  Stack Exchange: 1 new posts", "  GitHub: 2 new posts",
      "  → list_problems", "  → list_new_signals", "Most posts are noise (self-promotion, one-off bugs).", "  → ignore_signals",
      "Three posts match 'agencies re-key client data'; adding as evidence.", "  → add_evidence", "  → add_evidence",
      "New recurring problem: clinics juggling appointment no-shows across WhatsApp and spreadsheets.", "  → save_problem",
      "  → add_lead_from_signal", "Top problems: #1 agency data sync (82), #2 SaaS seat waste (61), #4 clinic no-shows (55). First step: book 5 agency-owner interviews."],
      done: () => { S.signalsNew = 0; const a = S.problems.find(p => p.id === 1); a.opportunity_score = 82;
        a.evidence.push({ id: 90, source: "reddit", community: "r/smallbusiness", engagement: 57, url: "https://www.reddit.com/r/smallbusiness/", title: "Too many tools", author: "example_owner", quote: "Half my week is moving data between apps." });
        if (!S.problems.some(p => p.id === 4)) S.problems.push({ id: 4, status: "new", opportunity_score: 55, pain: 4, title: "Small clinics lose revenue to appointment no-shows",
          summary: "Clinics confirm appointments manually over WhatsApp and track them in spreadsheets; no-shows cost slots daily.", who_has_it: "Clinic owners and front-desk staff",
          willingness_to_pay: "One owner pays a part-time assistant just for reminders.", existing_tools: "WhatsApp, spreadsheets", validation_plan: "1. Call 5 local clinics.\n2. Ask how many no-shows per week and what they cost.",
          evidence: [{ id: 91, source: "reddit", community: "r/smallbusiness", engagement: 88, url: "https://www.reddit.com/r/smallbusiness/", title: "No-shows are killing us", author: "example_clinic", quote: "3-4 no-shows a day and we confirm everything by hand." }] });
        S.leads.push({ id: S.nextLead++, type: "design-partner", name: "example_owner", title: "Agency owner (Reddit)", status: "new", source_url: "https://www.reddit.com/r/smallbusiness/", notes: "Actively looking for a sync fix." }); } }),
    profile: () => ({ lines: ["  → get_profile_kit", "  → get_performance", "Writing for: Full Stack Engineer, AI Engineer, Founding Engineer.",
      "  → save_profile_section", "  → save_profile_section", "  → save_profile_section", "  → save_profile_section", "  → save_profile_section", "  → save_profile_section",
      "Top 3 changes today: 1) switch headline to option 1, 2) pin the 5 skills listed, 3) turn on Open to Work for recruiters only."],
      done: () => { S.kit.featured = { updated_at: iso(Date.now()), content: "1. GitHub repo: LinkedIn growth agent. Caption: 'Claude agent + MCP server + dashboard, built end to end.'\n2. Live demo link.\n3. Your best-performing post." };
        S.kit.outreach = { updated_at: iso(Date.now()), content: "Recruiter message:\nHi <name>, I'm a full stack engineer who builds AI-native products (React, Python, Claude agents, MCP). I saw you hire for <role> at <company>. Here's something I built end to end: <link>. Open to remote/hybrid roles; happy to talk.\n\nPost ideas:\n1. 'How I built an MCP server in a weekend'\n2. 'What an AI agent should never do without approval'\n3. 'From problem post to product idea: my Problem Radar'" };
        Object.values(S.kit).forEach(k => k.updated_at = iso(Date.now())); } }),
    insights: () => ({ lines: ["  → get_performance", "  → get_learnings", "  → list_posts",
      "Post #4 (story) got 8,420 impressions vs 3,110 for #5 (list).", "  → save_learning",
      "What's working: personal stories and specific questions. Try next week: a story post on a Tuesday vs a Thursday."],
      done: () => S.learnings.unshift({ id: S.learnings.length + 1, created_at: iso(Date.now()),
        text: "Specific questions at the end ('What's the incident that taught you most?') beat generic ones ('Thoughts?') on comments." }) }),
  };

  async function handle(method, path, q, body) {
    tick();
    let m;
    if (method === "GET" && path === "/api/status") return ok({
      linkedin: { connected: true, name: "Demo User (demo)", days_left: 52, app_configured: true },
      claude_configured: true, posts: counts(S.posts), leads: counts(S.leads), autopublish: S.autopublish,
      problems: S.problems.length, signals: { new: S.signalsNew },
      agent_running: Object.values(S.runs).find(r => r.status === "running")?.id || null,
      timezone: "Asia/Kolkata", profile_name: "Demo User" });
    if (path === "/api/config") { if (method === "PUT") { S.config = body.yaml; return ok({ ok: true }); } return ok({ yaml: S.config }); }

    if (method === "GET" && path === "/api/posts") {
      const st = q.get("status"); const l = S.posts.filter(p => !st || p.status === st);
      return ok(l.sort((a, b) => (a.scheduled_for || a.published_at || "").localeCompare(b.scheduled_for || b.published_at || "")));
    }
    if (method === "POST" && path === "/api/posts") {
      const p = { id: S.nextPost++, status: "draft", text: body.text, pillar: body.pillar || null, hook_type: null,
                  scheduled_for: body.scheduled_for || null, rationale: "Written manually" };
      S.posts.push(p); return ok({ id: p.id });
    }
    if ((m = path.match(/^\/api\/posts\/(\d+)$/)) && method === "PATCH") {
      const p = findPost(m[1]); if (!p) return fail("not found", 404);
      if (p.status === "published") return fail("already published");
      if (body.status && !["approved", "rejected", "draft"].includes(body.status)) return fail("bad status");
      if (body.text !== undefined && !body.status && p.status === "approved") p.status = "draft";
      Object.entries(body).forEach(([k, v]) => v !== null && v !== undefined && (p[k] = v));
      return ok(p);
    }
    if ((m = path.match(/^\/api\/posts\/(\d+)\/publish$/))) {
      const p = findPost(m[1]);
      if (p.status !== "approved") return fail(`Post ${p.id} is '${p.status}'. Only approved posts can be published.`);
      Object.assign(p, { status: "published", published_at: iso(Date.now()), linkedin_urn: "" });
      return ok({ post_id: p.id, url: null });
    }
    if ((m = path.match(/^\/api\/posts\/(\d+)\/stats$/))) { S.stats[m[1]] = body; return ok({ ok: true }); }
    if (path === "/api/performance") return ok({
      posts: S.posts.filter(p => p.status === "published").sort((a, b) => b.published_at.localeCompare(a.published_at))
        .map(p => ({ ...p, ...(S.stats[p.id] || {}) })), learnings: S.learnings });

    if (method === "GET" && path === "/api/leads") {
      const st = q.get("status"), min = +(q.get("min_score") ?? -1);
      const ty = q.get("type");
      return ok(S.leads.filter(l => (!st || l.status === st) && (!ty || (l.type || "customer") === ty) && (min < 0 || (l.score ?? -1) >= min))
        .sort((a, b) => (b.score ?? -1) - (a.score ?? -1)));
    }
    if (method === "POST" && path === "/api/leads") {
      S.leads.push({ id: S.nextLead++, status: "new", ...body }); return ok({ id: S.nextLead - 1 });
    }
    if (path === "/api/leads/import") {
      const text = await body.get("file").text(); const lines = text.trim().split(/\r?\n/);
      const start = lines.findIndex(l => /first name|^name/i.test(l)); const hdr = lines[start].toLowerCase().split(",");
      let added = 0;
      lines.slice(start + 1).forEach(line => { const c = line.split(","), r = Object.fromEntries(hdr.map((h, i) => [h.trim(), (c[i] || "").trim()]));
        const name = r.name || `${r["first name"] || ""} ${r["last name"] || ""}`.trim(); if (!name) return;
        S.leads.push({ id: S.nextLead++, status: "new", name, title: r.title || r.position, company: r.company,
                       location: r.location, profile_url: r.profile_url || r.url }); added++; });
      return ok({ added, skipped: Math.max(0, lines.length - start - 1 - added) });
    }
    if ((m = path.match(/^\/api\/leads\/(\d+)$/))) { Object.assign(findLead(m[1]), body); return ok({ ok: true }); }

    if (method === "GET" && path === "/api/problems") {
      const st = q.get("status");
      return ok(S.problems.filter(p => !st || p.status === st).sort((a, b) => b.opportunity_score - a.opportunity_score)
        .map(p => ({ ...p, mentions: p.evidence.length })));
    }
    if ((m = path.match(/^\/api\/problems\/(\d+)$/))) { S.problems.find(p => p.id === +m[1]).status = body.status; return ok({ ok: true }); }
    if (method === "POST" && path === "/api/signals") {
      if (!body.text.trim()) return fail("text is required"); S.signalsNew++; return ok({ id: 1000 + S.signalsNew });
    }
    if (path === "/api/profile-kit") return ok(S.kit);
    if ((m = path.match(/^\/api\/profile-kit\/(\w+)$/))) { S.kit[m[1]] = { content: body.content, updated_at: iso(Date.now()) }; return ok({ ok: true }); }
    if (path === "/api/agent/run") {
      if (Object.values(S.runs).some(r => r.status === "running")) return fail("The agent is already running a task.", 409);
      const id = Math.random().toString(16).slice(2, 10), plan = AGENT[body.task]();
      S.runs[id] = { id, task: body.task, note: body.note, status: "running", log: [], started: Date.now() / 1e3 };
      plan.lines.forEach((line, i) => setTimeout(() => { S.runs[id].log.push(line);
        if (i === plan.lines.length - 1) { plan.done(); S.runs[id].status = "done"; } save(); }, 700 * (i + 1)));
      return ok({ id });
    }
    if ((m = path.match(/^\/api\/agent\/runs\/(\w+)$/))) return S.runs[m[1]] ? ok(S.runs[m[1]]) : fail("not found", 404);
    if (path === "/api/autopublish") { S.autopublish.enabled = body.enabled; return ok(S.autopublish); }
    return fail("unknown demo endpoint " + path, 404);
  }

  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, opts = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.origin);
    if (!url.pathname.startsWith("/api/")) return realFetch(input, opts);
    const body = opts.body instanceof FormData ? opts.body : opts.body ? JSON.parse(opts.body) : null;
    await new Promise(r => setTimeout(r, 120));   // feel like a network
    const res = await handle((opts.method || "GET").toUpperCase(), url.pathname, url.searchParams, body);
    save(); return res;
  };

  window.lgDemoReset = () => { localStorage.removeItem(KEY); location.reload(); };
  window.open = ((orig) => (u, ...a) => u ? orig(u, ...a) : null)(window.open);
  document.addEventListener("click", e => {
    const a = e.target.closest?.('a[href="/auth/linkedin"]');
    if (a) { e.preventDefault(); alert("Demo mode: in the real app this opens LinkedIn's sign-in page."); }
  }, true);
})();
