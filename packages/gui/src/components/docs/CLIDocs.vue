<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { Terminal, Command, Settings, RotateCcw, Activity, Shield, ListTree, Workflow, HeartPulse, Radio, Code2 } from 'lucide-vue-next';
import CodeBlock from '../CodeBlock.vue';

const sections = [
  { id: 'installation', title: 'Installation', icon: Terminal },
  { id: 'cli-usage', title: 'CLI Usage', icon: Command },
  { id: 'ilm-policy', title: 'ILM Policy Management', icon: Settings },
  { id: 'snapshot-restore', title: 'Snapshot & Restore', icon: RotateCcw },
  { id: 'cluster-diagnostics', title: 'Cluster Diagnostics', icon: Activity },
  { id: 'health', title: 'Health Assessment', icon: HeartPulse },
  { id: 'coverage', title: 'Coverage & Readiness', icon: Radio },
  { id: 'rbac-admin', title: 'RBAC Admin', icon: Shield },
  { id: 'task-monitor', title: 'Task Monitor', icon: ListTree },
  { id: 'ingest-pipes', title: 'Ingest Pipelines', icon: Workflow },
  { id: 'more-commands', title: 'More Commands', icon: Code2 }
];

const activeSection = ref('installation');

const handleScroll = () => {
  const elements = document.querySelectorAll('[data-section]');
  const mainContent = document.querySelector('.main-content');
  if (!mainContent) return;
  
  const mainContentTop = mainContent.getBoundingClientRect().top;
  const triggerOffset = mainContentTop + 250;

  let current = activeSection.value;
  elements.forEach((element) => {
    const rect = element.getBoundingClientRect();
    if (rect.top <= triggerOffset) {
      current = element.id;
    }
  });
  activeSection.value = current;
};

onMounted(() => {
  const mainContent = document.querySelector('.main-content');
  if (mainContent) {
    mainContent.addEventListener('scroll', handleScroll);
  }
});

onUnmounted(() => {
  const mainContent = document.querySelector('.main-content');
  if (mainContent) {
    mainContent.removeEventListener('scroll', handleScroll);
  }
});

const scrollToSection = (id: string) => {
  const element = document.getElementById(id);
  const mainContent = document.querySelector('.main-content');
  
  if (element && mainContent) {
    const headerOffset = 180;
    const elementPosition = element.getBoundingClientRect().top;
    const mainContentPosition = mainContent.getBoundingClientRect().top;
    
    // Calculate total layout offset relative to current scroll
    const offsetPosition = elementPosition - mainContentPosition + mainContent.scrollTop - headerOffset;

    mainContent.scrollTo({
      top: offsetPosition,
      behavior: 'smooth'
    });
  }
};
</script>

<template>
  <div class="docs-layout">
    <!-- Horizontal Top Navigation -->
    <nav class="top-nav">
      <div class="nav-container">
        <span class="nav-title">On this page:</span>
        <div class="nav-links">
          <button
            v-for="section in sections"
            :key="section.id"
            @click="scrollToSection(section.id)"
            :class="['nav-btn', { active: activeSection === section.id }]"
          >
            <component :is="section.icon" class="icon-small shrink-0" />
            <span class="text-left hidden-mobile">{{ section.title }}</span>
          </button>
        </div>
      </div>
    </nav>

    <!-- Main Content -->
    <main class="main-content">
      <!-- Hero Section -->
      <div class="hero-section">
        <div class="badge">
          <Terminal class="icon-badge text-accent" />
          <span>CLI Reference · 1.14.4</span>
        </div>
        <h1 class="page-title">
          Elastro <span class="gradient-text">CLI</span>
        </h1>
        <p class="subtitle">
          Manage clusters, health, coverage, snapshots, and ILM from the terminal.
        </p>
      </div>

      <!-- Installation -->
      <section id="installation" data-section class="doc-section">
        <h2 class="section-title">
          <Terminal class="icon-large text-primary" />
          Installation
        </h2>
        <p class="section-desc">
          The CLI is installed automatically when you install Elastro.
        </p>
        <CodeBlock
          code="# Install from PyPI
pip install elastro-client
pip install &quot;elastro-client[ingest-sql]&quot;   # optional SQL ingest

# Or install from source
pip install git+https://github.com/Fremen-Labs/elastro.git"
          language="bash"
          :showLineNumbers="true"
          title="Installation"
        />
      </section>

      <!-- CLI Usage -->
      <section id="cli-usage" data-section class="doc-section">
        <h2 class="section-title">
          <Command class="icon-large text-primary" />
          Common Commands
        </h2>
        <p class="section-desc">
          Initialize configuration and perform common operations.
        </p>
        <CodeBlock
          code="# Initialize configuration (TTY wizard)
elastro config init

# Create an index
elastro index create products --shards 3 --replicas 1

# Interactive wizards need a TTY
elastro index wizard
elastro template wizard

# Add a document
elastro doc index products --id 1 --file ./product.json

# Search documents (index refreshes by default)
elastro doc search products --term category=laptop

# Health and coverage
elastro -o json health status
elastro coverage check --all --skip-absent"
          language="bash"
          :showLineNumbers="true"
          title="Common Commands"
        />
      </section>

      <!-- ILM Management -->
      <section id="ilm-policy" data-section class="doc-section">
        <h2 class="section-title">
          <Settings class="icon-large text-primary" />
          ILM Policy Management
        </h2>
        <p class="section-desc">
          Easily manage your Index Lifecycle Management policies with an interactive wizard.
        </p>
        <CodeBlock
          code="# List all policies (Table View)
elastro ilm list

# List with full JSON details
elastro ilm list --full

# Create a policy using the interactive wizard (TTY)
elastro ilm create my-policy

# Create a policy from a file
elastro ilm create my-policy --file ./policy.json

# Explain lifecycle status for an index
elastro ilm explain my-index"
          language="bash"
          :showLineNumbers="true"
          title="ILM Commands"
        />
      </section>

      <!-- Snapshot & Restore -->
      <section id="snapshot-restore" data-section class="doc-section">
        <h2 class="section-title">
          <RotateCcw class="icon-large text-primary" />
          Snapshot & Restore
        </h2>
        <p class="section-desc">
          Manage backup repositories and restore data with confidence using the restoration wizard.
        </p>

        <h3 class="subsection-title">Repository Management</h3>
        <CodeBlock
          code="# List all repositories
elastro snapshot repo list

# Create a filesystem repository
elastro snapshot repo create my_backup fs --setting location=/tmp/backups

# Create an S3 repository
elastro snapshot repo create my_s3_backup s3 --setting bucket=my-bucket --setting region=us-east-1"
          language="bash"
          :showLineNumbers="true"
          title="Repository Commands"
        />

        <h3 class="subsection-title">Snapshot Operations</h3>
        <CodeBlock
          code="# List snapshots in a repository
elastro snapshot list my_backup

# Create a snapshot (async default)
elastro snapshot create my_backup snapshot_1

# Create and wait for completion
elastro snapshot create my_backup snapshot_2 --wait --indices &quot;logs-*,metrics-*&quot;"
          language="bash"
          :showLineNumbers="true"
          title="Snapshot Commands"
        />

        <h3 class="subsection-title">Restoration</h3>
        <CodeBlock
          code="# Restore a snapshot using the interactive wizard (TTY)
elastro snapshot restore
# Launches a wizard to select repo -> snapshot -> indices -> rename pattern

# Restore specific indices from CLI
elastro snapshot restore my_backup snapshot_1 --indices &quot;logs-*&quot; --yes"
          language="bash"
          :showLineNumbers="true"
          title="Restore Commands"
        />
      </section>

      <!-- Cluster Diagnostics -->
      <section id="cluster-diagnostics" data-section class="doc-section">
        <h2 class="section-title">
          <Activity class="icon-large text-primary" />
          Cluster Diagnostics
        </h2>
        <p class="section-desc">
          Identify root causes for unassigned shards and manage global cluster routing logic without deciphering dense JSON responses.
        </p>

        <CodeBlock
          code="# Explain why an index has yellow/red unassigned shards
elastro cluster allocation --index my-broken-index

# View persistent and transient allocation settings
elastro cluster settings

# Update transient routing logic to 'none' for maintenance (--yes off TTY)
elastro cluster settings --enable-routing none --yes"
          language="bash"
          :showLineNumbers="true"
          title="Cluster Commands"
        />
      </section>

      <!-- Health Assessment -->
      <section id="health" data-section class="doc-section">
        <h2 class="section-title">
          <HeartPulse class="icon-large text-primary" />
          Health Assessment
        </h2>
        <p class="section-desc">
          Scored cluster assessments with fail-closed exit codes. JSON output has no ASCII banner.
        </p>
        <CodeBlock
          code="# Cluster health JSON
elastro -o json health status

# Full assessment (exit 2 when FAIL findings exist)
elastro health assess --fail-on fail

# Feature filters (disk does not include TLS findings)
elastro health assess --feature disk
elastro health assess --feature apm

# Remediation preview and rollback
elastro -o table health fix --dry-run
elastro health rollback list
elastro health rollback apply --id rb-abc123 --dry-run"
          language="bash"
          :showLineNumbers="true"
          title="Health Commands"
        />
      </section>

      <!-- Coverage -->
      <section id="coverage" data-section class="doc-section">
        <h2 class="section-title">
          <Radio class="icon-large text-primary" />
          Coverage &amp; Readiness
        </h2>
        <p class="section-desc">
          APM and Beats data-arrival checks, scratch-safe template apply, optional Fleet via env.
        </p>
        <CodeBlock
          code="# AND-gate over APM+Beats patterns; skip missing streams
elastro coverage check --all --skip-absent

# Scratch apply on a shared cluster (does not overwrite traces-apm*)
elastro coverage templates apply apm-traces --yes \\
  --policy-name elastro-scratch-apm --template-name elastro-scratch-apm \\
  --index-pattern 'elastro-scratch-traces-*'

# Fleet: JSON reports enabled=false when unset (no invented API keys)
elastro -o json coverage fleet status
# Optional: ELASTRO_FLEET_ENABLED, ELASTRO_FLEET_KIBANA_URL, ELASTRO_FLEET_API_KEY"
          language="bash"
          :showLineNumbers="true"
          title="Coverage Commands"
        />
      </section>

      <!-- RBAC Administration -->
      <section id="rbac-admin" data-section class="doc-section">
        <h2 class="section-title">
          <Shield class="icon-large text-primary" />
          RBAC Admin
        </h2>
        <p class="section-desc">
          Interrogate the Native Realm securely to dump active Users, application privileges, and cluster mapping Roles directly to your terminal.
        </p>

        <CodeBlock
          code="# List all existing Native Realm users
elastro security users

# Fetch a specific user's assigned roles profile
elastro security users --username elastic

# List all index and cluster Roles
elastro security roles

# Output complex mapped privileges for a single Role
elastro security roles --name kibana_admin"
          language="bash"
          :showLineNumbers="true"
          title="Security Commands"
        />
      </section>

      <!-- Task Monitor -->
      <section id="task-monitor" data-section class="doc-section">
        <h2 class="section-title">
          <ListTree class="icon-large text-primary" />
          Task Monitor
        </h2>
        <p class="section-desc">
          List running node tasks, evaluate execution duration, and forcefully cancel runaway background operations (like reindexing jobs) that hit circuit breakers.
        </p>

        <CodeBlock
          code="# List all high-level background node tasks (filters out 'search' pings)
elastro tasks list

# Hunt down a specific massive data ingestion job
elastro tasks list --action *reindex*

# Forcefully kill an active node task string (Format: Node_ID:Task_ID)
elastro tasks cancel pT_C3E0hSkmI3Q7Qlw_9Xg:1483 --yes"
          language="bash"
          :showLineNumbers="true"
          title="Tasks Commands"
        />
      </section>

      <!-- Ingest Pipelines -->
      <section id="ingest-pipes" data-section class="doc-section">
        <h2 class="section-title">
          <Workflow class="icon-large text-primary" />
          Ingest Pipelines
        </h2>
        <p class="section-desc">
          Validate un-mapped structure modifications securely. Test local JSON payload strings against live Grok and Dissect interceptors before committing bad indexes.
        </p>

        <CodeBlock
          code="# List all configured Ingest node pipelines
elastro ingest pipelines

# Fetch the specific processor array for a single pipeline
elastro ingest pipelines --id raw-logs-ingest

# Wizard needs a TTY; automation uses --file / --yes
elastro ingest pipeline create web-logs --file ./pipeline.json
elastro ingest pipeline delete web-logs --yes

# Simulate a raw JSON document injection securely against an interceptor
elastro ingest simulate raw-logs-ingest --doc '{&quot;_source&quot;: {&quot;message&quot;: &quot;10.0.0.1 - ERROR 500&quot;}}'"
          language="bash"
          :showLineNumbers="true"
          title="Ingest Commands"
        />
      </section>

      <!-- More commands -->
      <section id="more-commands" data-section class="doc-section">
        <h2 class="section-title">
          <Code2 class="icon-large text-primary" />
          More Commands
        </h2>
        <p class="section-desc">
          ES|QL, Painless, daemon, agent helpers, and ILM start/stop. Missing agent indices return empty results (exit 0).
        </p>
        <CodeBlock
          code="# ES|QL
elastro esql query 'FROM * | LIMIT 1'
elastro esql build -s '*' -w true --limit 1

# Painless (scaffold needs a TTY)
elastro painless test ./script.painless

# ILM cluster switch (--yes required)
elastro ilm start --dry-run
elastro ilm stop --yes

# Local search daemon
elastro daemon status

# Agent memory/tools (empty + exit 0 if indices are missing)
elastro memory search test
elastro tools search test

# utils templates/aliases list with no subcommand
elastro utils templates
elastro utils aliases"
          language="bash"
          :showLineNumbers="true"
          title="More Commands"
        />
      </section>
    </main>
  </div>
</template>

<style scoped>
.docs-layout {
  display: flex;
  flex-direction: column;
  position: relative;
  width: 100%;
}

/* Horizontal Top Navigation */
.top-nav {
  position: sticky;
  top: 0;
  z-index: 30;
  background: hsl(var(--background) / 0.8);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid hsl(var(--border) / 0.5);
  margin-bottom: 2rem;
  padding: 0.75rem 0;
}

.nav-container {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  width: 100%;
  padding: 0 1rem;
}

.nav-title {
  font-size: 0.875rem;
  font-weight: 600;
  color: hsl(var(--foreground));
  white-space: nowrap;
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  overflow-x: auto;
  padding-bottom: 2px;
}

/* Hide scrollbar for nav links */
.nav-links::-webkit-scrollbar {
  display: none;
}
.nav-links {
  -ms-overflow-style: none;
  scrollbar-width: none;
}

.nav-btn {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  border: 1px solid transparent;
  background: transparent;
  color: hsl(var(--muted-foreground));
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.nav-btn:hover {
  background: hsl(var(--muted) / 0.5);
  color: hsl(var(--foreground));
}

.nav-btn.active {
  background: hsl(var(--primary) / 0.1);
  color: hsl(var(--primary));
}

/* Main Content */
.main-content {
  flex: 1;
  width: 100%;
}

.hero-section {
  margin-bottom: 3rem;
  animation: fade-in 0.5s ease-out;
}

@keyframes fade-in {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  border-radius: 9999px;
  background: hsl(var(--card) / 0.4);
  backdrop-filter: blur(8px);
  border: 1px solid hsl(var(--border) / 0.5);
  margin-bottom: 1.5rem;
}

.badge span {
  font-size: 0.875rem;
  font-weight: 500;
  color: hsl(var(--muted-foreground));
}

.text-accent {
  color: hsl(var(--teal));
}

.page-title {
  font-size: 3rem;
  font-weight: 800;
  margin-bottom: 1rem;
  letter-spacing: -0.025em;
}

.gradient-text {
  background: linear-gradient(to right, hsl(var(--primary)), hsl(var(--teal)));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.subtitle {
  font-size: 1.25rem;
  color: hsl(var(--muted-foreground));
  line-height: 1.6;
}

.doc-section {
  margin-bottom: 4rem;
  scroll-margin-top: 6rem;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 1.875rem;
  font-weight: 700;
  margin-bottom: 1rem;
  color: hsl(var(--foreground));
}

.text-primary {
  color: hsl(var(--primary));
}

.section-desc {
  font-size: 1.125rem;
  color: hsl(var(--muted-foreground));
  margin-bottom: 1.5rem;
}

.subsection-title {
  font-size: 1.25rem;
  font-weight: 600;
  margin: 2rem 0 1rem;
  color: hsl(var(--foreground));
}

.icon-small {
  width: 1rem;
  height: 1rem;
}

.icon-badge {
  width: 1rem;
  height: 1rem;
}

.icon-large {
  width: 2rem;
  height: 2rem;
}

.shrink-0 {
  flex-shrink: 0;
}

.text-left {
  text-align: left;
}

/* Mobile Toggle */
.mobile-toggle {
  display: none;
}

@media (max-width: 1024px) {
  .sidebar {
    position: fixed;
    top: 4rem;
    left: 0;
    height: calc(100vh - 4rem);
    background: hsl(var(--background));
    transform: translateX(-100%);
    transition: transform 0.3s;
    border-right: 1px solid hsl(var(--border) / 0.5);
  }

  .sidebar-open {
    transform: translateX(0);
  }

  .mobile-toggle {
    display: block;
    position: fixed;
    top: 4rem;
    left: 0;
    right: 0;
    background: hsl(var(--background));
    border-bottom: 1px solid hsl(var(--border) / 0.5);
    padding: 0.75rem 1rem;
    z-index: 20;
  }

  .toggle-btn {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    background: transparent;
    border: none;
    color: hsl(var(--foreground));
    font-size: 0.875rem;
    font-weight: 500;
  }

  .main-content {
    padding-top: 4rem;
    padding-left: 1rem;
    padding-right: 1rem;
  }
}
</style>
