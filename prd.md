# **Product Requirements Document (PRD)**

# **TradeShock — Proactive Business Decision Intelligence Platform**

Product specification

Version 1.0

# **TradeShock**

**From external signals to verified business action.**

An event-driven, context-aware, agentic business intelligence platform that continuously monitors external and internal signals, investigates their impact on a company's operations, predicts potential risks, recommends decisions and executes approved actions.

| Attribute          | Definition                                                                |
| ------------------ | ------------------------------------------------------------------------- |
| Product type       | B2B intelligence and operational decision platform                        |
| Initial market     | US importers and distributors                                             |
| Primary users      | Business owners, procurement managers, operations managers, risk analysts |
| Architecture       | Event-driven modular monolith                                             |
| AI approach        | Hybrid deterministic + ML + agentic reasoning                             |
| Deployment         | Docker-based, self-hostable                                               |
| Licensing strategy | OSS-first                                                                 |
| Initial autonomy   | Read, investigate, analyze, recommend; human-approved writes              |
| Initial delivery   | One complete vertical workflow                                            |

## **1. Executive summary**

TradeShock addresses a fundamental problem in business operations:

Businesses receive information from many disconnected sources, but they lack a reliable mechanism to understand how that information affects their own operations and what they should do about it.

A geopolitical event, trade restriction, supplier financial deterioration, shipping disruption or commodity-price movement can have consequences across:

- Suppliers and their locations.
- Purchase orders and contractual obligations.
- Inventory and replenishment schedules.
- Customer commitments.
- Procurement costs and working capital.
- Revenue and gross margins.

Existing information systems frequently provide dashboards, alerts, reports and supplier records. However, the business still has to manually connect these signals, research the situation, calculate exposure, coordinate decisions and execute responses.

TradeShock closes that gap.

### **Product promise**

A user should be able to move from:

**Something happened externally → Is my business affected? → How much? → What evidence supports this? → What should I do? → Can the system execute it safely? → Did it work?**

The platform should proactively perform this process rather than waiting for users to ask questions.

### **Product philosophy**

Five principles govern the entire product:

1. Context before intelligence: understand the business before interpreting events.
2. Evidence before conclusions: no unsupported business claims.
3. Deterministic calculations before LLM-generated numbers.
4. Autonomy within boundaries: agents can investigate independently but cannot bypass authorization.
5. Recovery before perfection: failures must be detectable, recoverable and auditable.

# **2. Problem definition**

## **2.1 The underlying business problem**

Consider a US distributor sourcing products from multiple international suppliers.

A trade restriction is announced affecting a particular country and product category.

The announcement itself is easy to discover.

The difficult work begins afterward:

1. Determine whether the announcement is authoritative and current.
2. Identify which products and suppliers are affected.
3. Match suppliers to actual procurement records.
4. Identify outstanding purchase orders and shipments.
5. Calculate inventory coverage and potential shortages.
6. Estimate financial exposure.
7. Identify alternative suppliers.
8. Compare alternative sourcing scenarios.
9. Prepare recommendations.
10. Obtain internal approval.
11. Contact suppliers or modify authorized operational records.
12. Verify the resulting changes.

Today, this process may require several people, multiple applications, spreadsheets, research sessions and manual handoffs.

TradeShock aims to automate the information-intensive parts of this process while preserving human control over consequential decisions.

## **2.2 Jobs to be done**

| User                | Job                                                                  |
| ------------------- | -------------------------------------------------------------------- |
| Business owner      | Understand emerging threats to business continuity and profitability |
| Procurement manager | Identify supplier risks and sourcing alternatives                    |
| Operations manager  | Understand inventory and delivery consequences                       |
| Risk analyst        | Investigate events and produce defensible findings                   |
| Finance manager     | Quantify financial exposure and scenario costs                       |

## **2.3 Product boundaries**

TradeShock is:

- A proactive business intelligence system.
- An event monitoring and investigation platform.
- A supplier and operational risk intelligence system.
- A scenario analysis engine.
- A governed execution platform.

TradeShock is not:

- A generic chatbot.
- A general-purpose autonomous employee.
- A replacement for ERP or procurement systems.
- A generic news aggregator.
- A financial forecasting product promising certainty.
- An autonomous purchasing system.

# **3. Initial ICP and market boundary**

The initial target is deliberately narrower than the eventual product architecture.

## **3.1 Initial customer segment**

**US-based small and midsize importers and distributors with meaningful international supplier dependencies.**

Potential characteristics:

- Multiple active overseas suppliers.
- Recurring purchase orders.
- Inventory-dependent operations.
- Exposure to shipping, tariff or supplier disruptions.
- Limited dedicated risk-intelligence resources.
- Operational data spread across spreadsheets and business applications.

Potential verticals:

| Segment                           | Example operational exposure                   |
| --------------------------------- | ---------------------------------------------- |
| Industrial equipment distributors | Overseas component dependency                  |
| Electronics distributors          | Component shortages and supplier concentration |
| Consumer goods importers          | Tariffs, freight and inventory disruption      |
| Automotive parts distributors     | Supplier and delivery dependency               |
| Specialty wholesalers             | Product availability and sourcing risk         |

These are candidate segments, not a claim that they have already been validated as buyers.

## **3.2 Initial user persona**

**Primary persona: Procurement / Operations Manager**

Needs:

- Know which suppliers require attention.
- Understand the financial impact of disruptions.
- Reduce manual research.
- Compare alternatives.
- Produce evidence-backed recommendations.
- Maintain a clear record of decisions.

## **3.3 Commercial validation requirements**

Before expanding the product, validate:

- Frequency of supplier disruptions.
- Current investigation time.
- Existing tools and data sources.
- Availability of historical operational data.
- Willingness to pay for proactive intelligence.
- Whether buyers prefer subscriptions, implementation projects or managed services.

# **4. Product architecture and capability map**

The product is divided into nine functional domains.

\#chatgpt-mermaid-\_r_qa\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_qa\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qa\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qa\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qa\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_qa\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_qa\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_qa\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_qa\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_qa\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qa\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qa\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_qa\_ p{margin:0;}#chatgpt-mermaid-\_r_qa\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_qa\_ .label text,#chatgpt-mermaid-\_r_qa\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .node rect,#chatgpt-mermaid-\_r_qa\_ .node circle,#chatgpt-mermaid-\_r_qa\_ .node ellipse,#chatgpt-mermaid-\_r_qa\_ .node polygon,#chatgpt-mermaid-\_r_qa\_ .node path{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .rough-node .label text,#chatgpt-mermaid-\_r_qa\_ .node .label text,#chatgpt-mermaid-\_r_qa\_ .image-shape .label,#chatgpt-mermaid-\_r_qa\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_qa\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .rough-node .label,#chatgpt-mermaid-\_r_qa\_ .node .label,#chatgpt-mermaid-\_r_qa\_ .image-shape .label,#chatgpt-mermaid-\_r_qa\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_qa\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_qa\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qa\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qa\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_qa\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qa\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qa\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qa\_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-\_r_qa\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_qa\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qa\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_qa\_ .icon-shape,#chatgpt-mermaid-\_r_qa\_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qa\_ .icon-shape p,#chatgpt-mermaid-\_r_qa\_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-\_r_qa\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_qa\_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qa\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_qa\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_qa\_ .node .neo-node{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_qa\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_qa\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node .neo-line path{stroke:rgb(172, 79, 35);filter:none;}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_qa\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_qa\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qa\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_qa\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qa\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qa\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qa\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_qa\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_qa\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .node rect,#chatgpt-mermaid-\_r_qa\_ .node circle,#chatgpt-mermaid-\_r_qa\_ .node ellipse,#chatgpt-mermaid-\_r_qa\_ .node polygon,#chatgpt-mermaid-\_r_qa\_ .node path{fill:rgb(74, 34, 6);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_qa\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_qa\_ .mermaid-decision .label-container{fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_qa\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_qa\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qa\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}External and Internal SignalsEvent IntelligenceEntity ResolutionBusiness Context EngineInvestigation OrchestratorResearch and EvidenceML PredictionDeterministic AnalyticsDecision IntelligencePolicy EngineHuman ApprovalControlled ExecutionOutcome Verification

## **4.1 Module 1: Data ingestion and source management**

**Purpose:** Continuously acquire structured and unstructured information.

### **External sources**

- News and public announcements.
- Government and regulatory publications.
- Trade and tariff updates.
- Shipping and logistics signals.
- Commodity and market data.
- Supplier websites and public disclosures.
- Public company financial information.

### **Internal sources**

- CSV and Excel files.
- Supplier master records.
- Purchase orders.
- Inventory records.
- Product catalogs.
- Shipment records.
- Customer commitments.
- Contracts and documents.
- ERP and procurement APIs.

### **Functional requirements**

| ID     | Requirement                                     | Priority |
| ------ | ----------------------------------------------- | -------- |
| ING-01 | Support configurable external source connectors | P0       |
| ING-02 | Support CSV and Excel uploads                   | P0       |
| ING-03 | Support PDF document ingestion                  | P0       |
| ING-04 | Validate source schemas                         | P0       |
| ING-05 | Normalize timestamps and currencies             | P0       |
| ING-06 | Preserve original source content and metadata   | P0       |
| ING-07 | Deduplicate incoming events                     | P0       |
| ING-08 | Retry transient source failures                 | P0       |
| ING-09 | Track source availability and freshness         | P1       |
| ING-10 | Support additional ERP integrations             | P1       |

Every source must have provenance information:

- Source identifier.
- Source URL or internal record ID.
- Retrieval timestamp.
- Publication timestamp, when available.
- Content hash.
- Extraction status.
- Source reliability classification.
- License and permitted-use information.

The system must distinguish source publication time from retrieval time.

## **4.2 Module 2: Event intelligence engine**

**Purpose:** Transform raw incoming information into structured, relevant business events.

### **Event processing lifecycle**

1. Receive incoming source item.
2. Normalize its structure.
3. Classify its event category.
4. Extract entities.
5. Detect duplicate or related events.
6. Assign event confidence.
7. Determine whether further investigation is necessary.
8. Persist event and provenance.
9. Trigger relevant workflows.

### **Initial event taxonomy**

- Trade restriction.
- Tariff change.
- Geopolitical disruption.
- Port or shipping disruption.
- Natural disaster.
- Supplier operational disruption.
- Supplier financial distress.
- Commodity price movement.
- Regulatory change.
- Product availability disruption.

### **Functional requirements**

| ID     | Requirement                                        | Priority |
| ------ | -------------------------------------------------- | -------- |
| EVT-01 | Classify incoming events                           | P0       |
| EVT-02 | Extract affected entities and locations            | P0       |
| EVT-03 | Detect duplicate events                            | P0       |
| EVT-04 | Associate related events                           | P1       |
| EVT-05 | Track event status and revisions                   | P0       |
| EVT-06 | Identify potentially affected product categories   | P0       |
| EVT-07 | Calculate event relevance against business context | P0       |
| EVT-08 | Support configurable event watchlists              | P1       |

An event's severity and business impact must be separate fields.

A high-severity event may be irrelevant to a particular business. A relatively minor event may materially affect a business with concentrated supplier exposure.

## **4.3 Module 3: Business context and knowledge engine**

This is the central product differentiator.

The platform must maintain a continuously updated representation of the business.

### **Initial domain entities**

| Entity            | Important attributes                             |
| ----------------- | ------------------------------------------------ |
| Company           | Name, location, industry                         |
| Supplier          | Identity, location, status, financial indicators |
| Supplier location | Country, region, coordinates                     |
| Product           | Name, category, description                      |
| SKU               | Identifier, supplier, unit                       |
| Commodity         | Category, pricing reference                      |
| Purchase order    | Amount, currency, quantity, dates, status        |
| Shipment          | Origin, destination, carrier, ETA, status        |
| Inventory         | Quantity, location, availability                 |
| Customer          | Identity, commitments                            |
| Contract          | Terms, expiry, supplier relationships            |
| External event    | Category, source, affected entities              |
| Investigation     | Trigger, state, findings                         |
| Evidence          | Source, excerpt, provenance                      |
| Finding           | Conclusion, confidence, supporting evidence      |
| Recommendation    | Proposed response                                |
| Action            | Authorized operation and result                  |

### **Relationship model**

For example:

- A supplier provides several SKUs.
- A supplier operates across several locations.
- A purchase order references a supplier and SKUs.
- A shipment fulfills one or more purchase orders.
- An inventory record represents a product at a location.
- An external event affects a location, commodity or product.
- An investigation connects the event to business entities.

### **Context engine requirements**

| ID     | Requirement                              | Priority |
| ------ | ---------------------------------------- | -------- |
| CTX-01 | Maintain canonical business entities     | P0       |
| CTX-02 | Resolve supplier identity across sources | P0       |
| CTX-03 | Maintain entity relationships            | P0       |
| CTX-04 | Track data provenance                    | P0       |
| CTX-05 | Track conflicting records                | P0       |
| CTX-06 | Identify missing information             | P0       |
| CTX-07 | Support semantic retrieval               | P0       |
| CTX-08 | Track entity confidence and verification | P0       |
| CTX-09 | Maintain temporal record history         | P1       |

**Important:** pgvector is a retrieval mechanism, not the business context model itself. PostgreSQL relational tables remain authoritative for structured business facts.

## **4.4 Module 4: Agentic investigation engine**

**Purpose:** Autonomously investigate events using bounded capabilities.

Do not build a collection of independent agents communicating without supervision.

Use a central workflow orchestrator with specialized tools and bounded agent responsibilities.

### **Initial agent capabilities**

| Capability         | Responsibility                                   |
| ------------------ | ------------------------------------------------ |
| Event Analyst      | Interpret incoming event                         |
| Entity Resolver    | Identify affected business entities              |
| Research Agent     | Retrieve relevant internal and external evidence |
| Document Analyst   | Extract information from documents               |
| Impact Analyst     | Request deterministic calculations               |
| Scenario Analyst   | Evaluate hypothetical situations                 |
| Decision Analyst   | Generate evidence-backed recommendations         |
| Action Agent       | Execute approved operations                      |
| Verification Agent | Verify action outcomes                           |

These can initially be implemented as modules within a smaller number of worker processes.

### **Agent execution requirements**

- Typed input and output schemas.
- Explicit tool permissions.
- Maximum execution steps.
- Maximum model-call budget.
- Timeout limits.
- Retry budgets.
- Evidence requirements.
- Confidence thresholds.
- Complete execution traces.
- Human escalation when requirements are not met.

### **Investigation state machine**

\#chatgpt-mermaid-\_r_qh\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_qh\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qh\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qh\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qh\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_qh\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_qh\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_qh\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_qh\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_qh\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_qh\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_qh\_ p{margin:0;}#chatgpt-mermaid-\_r_qh\_ defs [id$="-barbEnd"]{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ g.stateGroup text{fill:rgb(172, 79, 35);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_qh\_ g.stateGroup text{fill:rgb(237, 237, 237);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_qh\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ g.stateGroup rect{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qh\_ g.stateGroup line{stroke:rgb(175, 175, 175);stroke-width:1;}#chatgpt-mermaid-\_r_qh\_ .transition{stroke:rgb(175, 175, 175);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_qh\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_qh\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_qh\_ .state-note{stroke:rgb(217, 163, 55);fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qh\_ .state-note text{fill:rgb(237, 237, 237);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_qh\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(52, 24, 11);opacity:0.5;}#chatgpt-mermaid-\_r_qh\_ .edgeLabel .label rect{fill:rgb(52, 24, 11);opacity:0.5;}#chatgpt-mermaid-\_r_qh\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qh\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qh\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qh\_ .edgeLabel .label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .label div .edgeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .stateLabel text{fill:rgb(237, 237, 237);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_qh\_ .node circle.state-start{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ .node .fork-join{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ .node circle.state-end{fill:rgb(172, 79, 35);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_qh\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_qh\_ .node rect{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qh\_ .node polygon{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qh\_ [id$="-barbEnd"]{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qh\_ .statediagram-cluster rect{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qh\_ .cluster-label,#chatgpt-mermaid-\_r_qh\_ .nodeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_qh\_ .statediagram-state .divider{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qh\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_qh\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_qh\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qh\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_qh\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_qh\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qh\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_qh\_ .statediagram-note rect{fill:rgb(48, 48, 48);stroke:rgb(217, 163, 55);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_qh\_ .statediagram-note rect{fill:rgb(48, 48, 48);stroke:rgb(217, 163, 55);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_qh\_ .statediagram-note text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .statediagram-note .nodeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_qh\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_qh\_ [id$="-dependencyEnd"]{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);stroke-width:1;}#chatgpt-mermaid-\_r_qh\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(52, 24, 11);stroke:url(#chatgpt-mermaid-\_r_qh\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ .node .neo-node{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_qh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_qh\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node .neo-line path{stroke:rgb(172, 79, 35);filter:none;}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_qh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_qh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_qh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qh\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}TriggeredEnrichingInvestigatingEvidenceReviewCalculatingDecisionReadyAwaitingApprovalNeedsMoreDataApprovedRejectedExecutingVerifyingCompletedRecoveryHumanEscalationClosed

An investigation must be resumable after a process crash or worker restart.

## **4.5 Module 5: Deterministic analytics engine**

**Purpose:** Calculate operational and financial impact using reproducible business logic.

LLMs must never be the authoritative calculation engine.

### **Initial calculations**

**Inventory coverage**

\\[ CoverageDays = \frac{AvailableInventory}{AverageDailyDemand} \\]

**Potential shortage**

\\[ Shortage = \max(0, DemandDuringDisruption-AvailableInventory) \\]

**Purchase-order exposure**

\\[ POExposure = \sum\_{i=1}^{n} OutstandingPOValue_i \\]

**Estimated incremental sourcing cost**

\\[ IncrementalCost = AlternativeLandedCost - CurrentLandedCost \\]

**Estimated disruption cost**

\\[ DisruptionCost = ShortageCost + ExpeditingCost + IncrementalSourcingCost \\]

The model must explicitly document assumptions, exclusions and double-counting risks. These equations are starting points, not complete accounting standards.

### **Calculation requirements**

- Currency-safe arithmetic.
- Decimal or integer minor-unit monetary representation.
- Explicit currency conversion rates and timestamps.
- Versioned calculation definitions.
- Reproducible input snapshots.
- Missing-input detection.
- Unit validation.
- Calculation provenance.
- Independent test fixtures.

### **Missing-data policy**

Never silently substitute:

- Missing inventory with zero.
- Missing purchase-order values with zero.
- Missing delivery dates with estimated dates.
- Unknown currencies with USD.
- Unverified supplier matches with confirmed relationships.

Represent missingness explicitly.

## **4.6 Module 6: Scoped ML pipeline**

**Purpose:** Produce measurable predictions that improve investigation prioritization and risk analysis.

The ML subsystem is a real training, evaluation and deployment pipeline, not merely an LLM calling a model API.

### **Initial model candidates**

| Model                         | Target                    | Algorithm                     |
| ----------------------------- | ------------------------- | ----------------------------- |
| Supplier delay prediction     | Late delivery probability | Logistic regression / XGBoost |
| Supplier disruption risk      | Disruption classification | Gradient boosting             |
| Delivery deviation            | Delay magnitude           | Regression                    |
| Procurement anomaly detection | Unusual behaviour         | Isolation Forest              |
| Supplier prioritization       | Investigation priority    | Calibrated classifier         |

Only models with adequate historical labels and evaluation data should be deployed.

### **ML lifecycle**

\#chatgpt-mermaid-\_r_qo\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_qo\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qo\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qo\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qo\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_qo\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_qo\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_qo\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_qo\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_qo\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qo\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qo\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_qo\_ p{margin:0;}#chatgpt-mermaid-\_r_qo\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_qo\_ .label text,#chatgpt-mermaid-\_r_qo\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .node rect,#chatgpt-mermaid-\_r_qo\_ .node circle,#chatgpt-mermaid-\_r_qo\_ .node ellipse,#chatgpt-mermaid-\_r_qo\_ .node polygon,#chatgpt-mermaid-\_r_qo\_ .node path{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .rough-node .label text,#chatgpt-mermaid-\_r_qo\_ .node .label text,#chatgpt-mermaid-\_r_qo\_ .image-shape .label,#chatgpt-mermaid-\_r_qo\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_qo\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .rough-node .label,#chatgpt-mermaid-\_r_qo\_ .node .label,#chatgpt-mermaid-\_r_qo\_ .image-shape .label,#chatgpt-mermaid-\_r_qo\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_qo\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_qo\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qo\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qo\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_qo\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qo\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qo\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qo\_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-\_r_qo\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_qo\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qo\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_qo\_ .icon-shape,#chatgpt-mermaid-\_r_qo\_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qo\_ .icon-shape p,#chatgpt-mermaid-\_r_qo\_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-\_r_qo\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_qo\_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qo\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_qo\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_qo\_ .node .neo-node{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_qo\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_qo\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node .neo-line path{stroke:rgb(172, 79, 35);filter:none;}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_qo\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_qo\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qo\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_qo\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qo\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qo\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qo\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_qo\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_qo\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .node rect,#chatgpt-mermaid-\_r_qo\_ .node circle,#chatgpt-mermaid-\_r_qo\_ .node ellipse,#chatgpt-mermaid-\_r_qo\_ .node polygon,#chatgpt-mermaid-\_r_qo\_ .node path{fill:rgb(74, 34, 6);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_qo\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_qo\_ .mermaid-decision .label-container{fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_qo\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_qo\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qo\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Historical DataData ValidationFeature EngineeringVersioned DatasetModel TrainingExperiment TrackingTemporal EvaluationAcceptance CriteriaCandidate ModelRejectHuman Promotion ApprovalModel RegistryInferenceMonitoringDrift or Performance AlertControlled RetrainingPassFail

### **Required components**

| Capability          | Technology              |
| ------------------- | ----------------------- |
| Data processing     | Pandas / Polars         |
| Feature engineering | Python / SQL            |
| Training            | scikit-learn / XGBoost  |
| Experiment tracking | MLflow                  |
| Model registry      | MLflow                  |
| Data validation     | Pandera                 |
| Drift monitoring    | Evidently               |
| Inference           | Python worker / FastAPI |
| Scheduling          | Temporal                |

### **ML functional requirements**

- Dataset versioning.
- Reproducible training.
- Experiment comparison.
- Model artifact storage.
- Model registry.
- Baseline evaluation.
- Temporal train/test separation.
- Precision and recall reporting.
- Probability calibration.
- Drift monitoring.
- Model version tracking.
- Controlled promotion.
- Rollback.

### **ML safety requirements**

- Never present an uncalibrated score as a probability.
- Clearly distinguish predictions from verified facts.
- Include model version and inference timestamp.
- Record input feature provenance.
- Reject inference when required features are unavailable.
- Do not automatically promote newly trained models.
- Do not train on unreviewed agent-generated conclusions as ground truth.

**MVP constraint:** One genuinely evaluated predictive model is more valuable than five poorly validated models.

## **4.7 Module 7: Scenario analysis engine**

Users must be able to investigate hypothetical situations.

Examples:

- What if tariffs increase by 10%?
- What if Supplier A stops deliveries for 30 days?
- What if freight costs increase by 20%?
- What if inventory falls below 14 days?
- What if an alternative supplier costs 15% more?

### **Requirements**

- Scenario creation.
- Editable assumptions.
- Scenario comparison.
- Calculation snapshots.
- Sensitivity analysis.
- Missing-data warnings.
- Result provenance.
- Scenario export.

Scenario calculations must remain deterministic for the same inputs and calculation version.

## **4.8 Module 8: Human approval and execution engine**

The system should autonomously investigate and recommend actions, but consequential writes require explicit authorization.

### **Autonomy policy**

| Action                       | Permission                         |
| ---------------------------- | ---------------------------------- |
| Read internal records        | Autonomous, subject to permissions |
| Read public sources          | Autonomous                         |
| Extract documents            | Autonomous                         |
| Calculate KPIs               | Autonomous                         |
| Generate recommendations     | Autonomous                         |
| Draft communications         | Autonomous                         |
| Send supplier communications | Approval required                  |
| Modify purchase orders       | Approval required                  |
| Change supplier records      | Approval required                  |
| Make financial commitments   | Explicit authorization             |
| Execute payments             | Out of scope                       |

### **Approval requirements**

- Approver identity.
- Requested action.
- Reason for action.
- Supporting evidence.
- Financial impact.
- Policy evaluation.
- Approval timestamp.
- Expiration.
- Execution result.

Approval must be bound to a specific action payload or payload hash. If the action changes after approval, require fresh authorization.

## **4.9 Module 9: Verification and continuous monitoring**

The system must close the loop after execution.

Example:

1. An approved supplier communication is sent.
2. Delivery status is checked.
3. A response is received.
4. Relevant information is extracted.
5. Supplier records are updated only through authorized procedures.
6. The investigation is reassessed.
7. The final outcome is recorded.

The platform must support reopening completed investigations when material new evidence appears.

# **5. Product interface requirements**

## **5.1 Primary navigation**

1. Command Center
2. Investigations
3. Business Context
4. Scenario Lab
5. Action Center
6. Evidence & Audit
7. Models & Intelligence
8. Integrations
9. Settings

## **5.2 Command Center**

The main dashboard should answer:

- What changed?
- What matters to this business?
- What needs attention?
- What decisions are pending?
- What is the current operational exposure?

### **Dashboard widgets**

- Active investigations.
- High-priority events.
- Suppliers under observation.
- Potential inventory exposure.
- Pending approvals.
- Recent verified outcomes.
- Source health.
- Investigation processing health.

All metrics must be based on persisted data, not hardcoded demo figures.

## **5.3 Investigation workspace**

This is the most important interface.

Every investigation should include:

- Event summary.
- Original source.
- Timeline.
- Affected entities.
- Supplier relationships.
- Relevant purchase orders.
- Inventory exposure.
- Supporting evidence.
- Conflicting evidence.
- Missing information.
- ML predictions.
- Deterministic calculations.
- Scenario comparisons.
- Recommendations.
- Approval status.
- Agent execution trace.
- Final outcome.

## **5.4 Business context explorer**

Users should be able to navigate relationships between:

- Suppliers.
- Locations.
- Products.
- Purchase orders.
- Shipments.
- Inventory.
- Customers.
- External events.

Include search, filtering, record history and provenance.

## **5.5 Scenario Lab**

Users should be able to modify assumptions and compare resulting outcomes.

Include:

- Baseline scenario.
- Alternative scenarios.
- Input assumptions.
- Resulting financial and operational impact.
- Comparison charts.
- Exportable reports.

## **5.6 Action Center**

Display:

- Pending approvals.
- Approved actions.
- Rejected actions.
- Executed actions.
- Failed actions.
- Reconciliation status.

No decorative or nonfunctional action buttons.

## **5.7 Evidence & Audit**

Provide a searchable record of:

- Original sources.
- Retrieved documents.
- Extracted information.
- Calculations.
- Predictions.
- Model versions.
- Agent traces.
- Human decisions.
- Executed actions.
- Verification results.

## **5.8 Models & Intelligence**

Display:

- Available models.
- Model versions.
- Training datasets.
- Evaluation metrics.
- Prediction history.
- Drift indicators.
- Deployment status.
- Promotion and rollback history.

# **6. Docker sandbox subsystem**

This is a first-class platform capability.

The sandbox provides isolated execution for controlled computational workloads.

## **6.1 Intended workloads**

- CSV and Excel transformations.
- PDF processing.
- ML training and evaluation.
- Batch inference.
- Scenario simulation.
- Data validation.
- Controlled Python analytical jobs.

Arbitrary user-provided code execution is excluded from the MVP.

## **6.2 Execution architecture**

\#chatgpt-mermaid-\_r_qv\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_qv\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qv\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_qv\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_qv\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_qv\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_qv\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_qv\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_qv\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_qv\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qv\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qv\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_qv\_ p{margin:0;}#chatgpt-mermaid-\_r_qv\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_qv\_ .label text,#chatgpt-mermaid-\_r_qv\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .node rect,#chatgpt-mermaid-\_r_qv\_ .node circle,#chatgpt-mermaid-\_r_qv\_ .node ellipse,#chatgpt-mermaid-\_r_qv\_ .node polygon,#chatgpt-mermaid-\_r_qv\_ .node path{fill:rgb(52, 24, 11);stroke:rgb(172, 79, 35);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .rough-node .label text,#chatgpt-mermaid-\_r_qv\_ .node .label text,#chatgpt-mermaid-\_r_qv\_ .image-shape .label,#chatgpt-mermaid-\_r_qv\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_qv\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .rough-node .label,#chatgpt-mermaid-\_r_qv\_ .node .label,#chatgpt-mermaid-\_r_qv\_ .image-shape .label,#chatgpt-mermaid-\_r_qv\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_qv\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_qv\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qv\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qv\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_qv\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qv\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qv\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qv\_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-\_r_qv\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_qv\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_qv\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_qv\_ .icon-shape,#chatgpt-mermaid-\_r_qv\_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_qv\_ .icon-shape p,#chatgpt-mermaid-\_r_qv\_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-\_r_qv\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_qv\_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_qv\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_qv\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_qv\_ .node .neo-node{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_qv\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_qv\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node .neo-line path{stroke:rgb(172, 79, 35);filter:none;}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_qv\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_qv\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qv\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_qv\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_qv\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qv\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(255, 183, 144);}#chatgpt-mermaid-\_r_qv\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_qv\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_qv\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .node rect,#chatgpt-mermaid-\_r_qv\_ .node circle,#chatgpt-mermaid-\_r_qv\_ .node ellipse,#chatgpt-mermaid-\_r_qv\_ .node polygon,#chatgpt-mermaid-\_r_qv\_ .node path{fill:rgb(74, 34, 6);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_qv\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_qv\_ .mermaid-decision .label-container{fill:rgb(40, 17, 5);stroke:rgb(92, 56, 31);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_qv\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_qv\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_qv\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Workflow / AgentTyped Job RequestPermission and Policy CheckSandbox SchedulerCreate Isolated ContainerMount Temporary WorkspaceExecute JobExit StatusValidate OutputCapture LogsPersist ArtifactsRetry or EscalateStructured ResultSuccessFailure

## **6.3 Sandbox requirements**

| ID      | Requirement                          |
| ------- | ------------------------------------ |
| SBOX-01 | Execute approved container images    |
| SBOX-02 | Run containers as non-root           |
| SBOX-03 | Disable privileged execution         |
| SBOX-04 | Disable network access by default    |
| SBOX-05 | Apply CPU and memory limits          |
| SBOX-06 | Apply execution timeout              |
| SBOX-07 | Use isolated temporary workspaces    |
| SBOX-08 | Prevent Docker socket access         |
| SBOX-09 | Capture structured execution logs    |
| SBOX-10 | Clean up temporary resources         |
| SBOX-11 | Validate output schemas              |
| SBOX-12 | Persist required artifacts           |
| SBOX-13 | Track resource consumption           |
| SBOX-14 | Audit execution requests and results |

Use Docker Engine initially. Evaluate gVisor or Firecracker if future workloads require stronger isolation against actively hostile code.

# **7. Event-driven and reliability architecture**

## **7.1 Recommended technology stack**

| Layer                   | Technology                    | Licensing approach          |
| ----------------------- | ----------------------------- | --------------------------- |
| Frontend                | Next.js, React                | MIT                         |
| Backend                 | FastAPI                       | MIT                         |
| Database                | PostgreSQL                    | PostgreSQL License          |
| Vector search           | pgvector                      | PostgreSQL License          |
| Durable orchestration   | Temporal Server               | MIT                         |
| Initial event transport | PostgreSQL-backed event inbox | PostgreSQL License          |
| Optional event broker   | Valkey                        | BSD                         |
| AI framework            | PydanticAI                    | OSS; verify release license |
| ML                      | scikit-learn                  | BSD                         |
| Advanced ML             | XGBoost                       | Apache 2.0                  |
| ML tracking             | MLflow                        | Apache 2.0                  |
| ML monitoring           | Evidently                     | Apache 2.0 core             |
| Data validation         | Pandera                       | MIT                         |
| Document extraction     | Docling                       | MIT                         |
| Container runtime       | Docker Engine                 | Apache 2.0                  |
| Container isolation     | gVisor                        | Apache 2.0                  |
| Telemetry               | OpenTelemetry                 | Apache 2.0                  |
| Metrics                 | Prometheus                    | Apache 2.0                  |
| Dashboards              | Grafana                       | AGPLv3                      |
| Log aggregation         | Grafana Loki                  | AGPLv3                      |
| Error tracking          | Sentry                        | Edition-specific licensing  |
| Object storage          | SeaweedFS                     | Apache 2.0                  |
| Reverse proxy           | Caddy                         | Apache 2.0                  |

Licensing must be verified against the exact versions and editions selected before implementation and distribution.

### **Architecture decision: avoid premature infrastructure**

Do not introduce Kafka, Kubernetes or a microservice mesh in the first release.

Start with:

- One application deployment.
- Separate background worker processes.
- PostgreSQL.
- Temporal.
- A small event ingestion layer.
- Docker job runner.

Add Kafka only when measured throughput, replay, retention or consumer isolation requirements justify it.

## **7.2 Reliability requirements**

| ID     | Requirement                     |
| ------ | ------------------------------- |
| REL-01 | Idempotent event ingestion      |
| REL-02 | Idempotent business actions     |
| REL-03 | Exponential backoff with jitter |
| REL-04 | Dead-letter handling            |
| REL-05 | Circuit breakers                |
| REL-06 | Rate limiting                   |
| REL-07 | Durable workflow checkpoints    |
| REL-08 | Workflow resumption             |
| REL-09 | External action reconciliation  |
| REL-10 | Structured logs                 |
| REL-11 | Distributed tracing             |
| REL-12 | Health checks                   |
| REL-13 | Database backup                 |
| REL-14 | Restore testing                 |
| REL-15 | Graceful degradation            |

### **Self-healing definition**

Self-healing does not mean agents modify production code autonomously.

It means:

1. Detect failure.
2. Classify failure.
3. Determine whether retry is safe.
4. Recover within defined limits.
5. Reconcile external state.
6. Escalate if recovery fails.
7. Preserve complete diagnostic information.

# **8. Security and governance**

Security is required from the first release.

### **Authentication and authorization**

- User authentication.
- Organization/tenant isolation.
- Role-based access control.
- Least-privilege integration credentials.
- Read/write permission separation.
- Approval authority separation.

### **Data security**

- TLS for communication.
- Encrypted storage.
- Secure secret management.
- Data retention policies.
- Tenant-scoped database queries.
- Secure document storage.
- Auditable data access.

### **Agent security**

- External content treated as untrusted.
- Prompt injection defenses.
- Tool allowlists.
- Strict schema validation.
- No unrestricted shell access.
- No direct database mutation by agents.
- No permission escalation.
- Policy engine enforced outside the LLM.

### **Audit requirements**

Every consequential action must record:

- Initiating user or system identity.
- Triggering event.
- Supporting evidence.
- Policy evaluation.
- Approval details.
- Exact action payload.
- Execution result.
- Verification result.

# **9. Non-functional requirements**

Initial targets are engineering acceptance targets, not externally verified service guarantees.

| Category            | Initial target                                              |
| ------------------- | ----------------------------------------------------------- |
| Reliability         | Durable recovery from worker restarts                       |
| Event deduplication | No duplicate business actions from duplicate event delivery |
| Data integrity      | Transactional updates for critical records                  |
| Investigation       | Resumable across process restarts                           |
| Evidence            | All material findings traceable                             |
| Calculation         | Reproducible from stored inputs                             |
| Security            | Tenant isolation and least privilege                        |
| Observability       | Correlation IDs across workflows                            |
| Scalability         | Independently scalable ingestion and workers                |
| Portability         | Docker-based reproducible deployment                        |
| Maintainability     | Versioned schemas, APIs and policies                        |
| Cost                | Track cost per completed investigation                      |

### **Initial operational targets**

- Normal event ingestion: p95 under 5 seconds after receipt, excluding slow external source polling.
- Dashboard API: p95 under 500 ms for ordinary indexed queries.
- Failed transient jobs: recover within configured retry policies.
- No silent loss of accepted events.
- No unauthorized consequential writes.
- Every completed investigation has a final status and execution record.

Investigation completion time will depend on source availability, document size, model latency and research complexity. It should be measured rather than promised as a universal SLA.

# **10. Unit economics and cost intelligence**

Cost optimization is a core product and engineering requirement.

The system must understand its own operating economics.

## **10.1 Cost categories**

- LLM input and output tokens.
- External API requests.
- Document processing.
- Infrastructure allocation.
- Storage.
- Container execution.
- Human review.
- Retry and remediation.
- Monitoring and maintenance.

## **10.2 Required metrics**

\\[ CostPerInvestigation = \frac{TotalInvestigationCost}{CompletedInvestigations} \\]

\\[ CostPerSuccessfulAction = \frac{TotalExecutionCost}{VerifiedSuccessfulActions} \\]

\\[ AutomationCoverage = \frac{SuccessfullyAutomatedEligibleTasks}{TotalEligibleTasks} \\]

\\[ NetBusinessValue = VerifiedBenefits - TotalOperatingCost \\]

Maintain separate measurements for:

- Gross modeled exposure.
- Potentially mitigated exposure.
- Independently verified avoided cost.
- Actual operating expenditure.

Never report a modeled risk reduction as realized savings.

## **10.3 Cost optimization mechanisms**

- Model routing by task complexity.
- Context caching where semantically safe.
- Deduplicated research.
- Batch inference.
- Incremental data processing.
- Bounded retries.
- API response caching.
- Selective document extraction.
- Background execution.
- Resource-limited containers.
- Investigation budgets.

Every investigation should have configurable execution and monetary budgets.

# **11. Data model and persistence**

Use PostgreSQL as the primary system of record.

### **Suggested schema boundaries**

| Schema         | Responsibilities                            |
| -------------- | ------------------------------------------- |
| identity       | Organizations, users, roles                 |
| business       | Suppliers, products, inventory, orders      |
| sources        | Connectors, source records, ingestion state |
| events         | Normalized events and correlations          |
| context        | Entity relationships and temporal records   |
| investigations | Workflow state and findings                 |
| evidence       | Source references and extracted evidence    |
| analytics      | Calculation snapshots and results           |
| ml             | Datasets, models, predictions, evaluations  |
| scenarios      | Scenario definitions and outputs            |
| policies       | Permissions and approval rules              |
| actions        | Action requests, approvals and executions   |
| audit          | Immutable-style audit records               |
| observability  | Operational metadata and usage costs        |

Use JSONB only where flexible source-specific payloads are justified. Core business relationships should use relational tables and foreign keys.

### **Essential engineering patterns**

- UUID identifiers.
- Explicit tenant IDs.
- Database constraints.
- Transaction boundaries.
- Optimistic concurrency where appropriate.
- Schema migrations.
- Temporal history for important records.
- Unique idempotency constraints.
- Outbox/inbox patterns for reliable event processing.

# **12. API requirements**

The initial API should expose the following resources.

| Resource                  | Main operations                         |
| ------------------------- | --------------------------------------- |
| `/api/v1/events`          | List, retrieve, acknowledge             |
| `/api/v1/investigations`  | Create, list, retrieve                  |
| `/api/v1/suppliers`       | Create, import, retrieve, update        |
| `/api/v1/products`        | Import, retrieve, update                |
| `/api/v1/purchase-orders` | Import, retrieve                        |
| `/api/v1/inventory`       | Import, retrieve                        |
| `/api/v1/evidence`        | Retrieve and search                     |
| `/api/v1/scenarios`       | Create, simulate, compare               |
| `/api/v1/recommendations` | Retrieve                                |
| `/api/v1/approvals`       | Approve, reject                         |
| `/api/v1/actions`         | Retrieve, execute through authorization |
| `/api/v1/models`          | List and inspect                        |
| `/api/v1/predictions`     | Request and retrieve                    |
| `/api/v1/sources`         | Configure and inspect                   |
| `/api/v1/audit`           | Search audit records                    |
| `/api/v1/health`          | Health and readiness                    |

All write endpoints require authorization, validation and idempotency protection where appropriate.

# **13. End-to-end MVP workflow**

This is the primary acceptance scenario.

**Scenario:** A trade restriction affects a product category sourced by a US importer.

Action ExecutorHumanDecision AgentAnalyticsResearch AgentTemporalContext EngineEvent EngineIngestionExternal SourceAction ExecutorHumanDecision AgentAnalyticsResearch AgentTemporalContext EngineEvent EngineIngestionExternal Source#chatgpt-mermaid-\_r_r6\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_r6\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_r6\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_r6\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_r6\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_r6\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_r6\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_r6\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_r6\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_r6\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_r6\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_r6\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_r6\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_r6\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_r6\_ p{margin:0;}#chatgpt-mermaid-\_r_r6\_ .actor{stroke:rgb(172, 79, 35);fill:rgb(52, 24, 11);stroke-width:1;}#chatgpt-mermaid-\_r_r6\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ rect.note[data-look="neo"]{stroke:rgb(217, 163, 55);fill:rgb(48, 48, 48);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ text.actor>tspan{fill:rgb(237, 237, 237);stroke:none;}#chatgpt-mermaid-\_r_r6\_ .actor-line{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_r6\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_r6\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(154, 154, 154);}#chatgpt-mermaid-\_r_r6\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(154, 154, 154);}#chatgpt-mermaid-\_r_r6\_ [id$="-arrowhead"] path{fill:rgb(154, 154, 154);stroke:rgb(154, 154, 154);}#chatgpt-mermaid-\_r_r6\_ .sequenceNumber{fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_r6\_ [id$="-sequencenumber"]{fill:rgb(154, 154, 154);}#chatgpt-mermaid-\_r_r6\_ [id$="-crosshead"] path{fill:rgb(154, 154, 154);stroke:rgb(154, 154, 154);}#chatgpt-mermaid-\_r_r6\_ .messageText{fill:rgb(237, 237, 237);stroke:none;}#chatgpt-mermaid-\_r_r6\_ .labelBox{stroke:rgba(255, 255, 255, 0.15);fill:rgb(0, 0, 0);filter:none;}#chatgpt-mermaid-\_r_r6\_ .labelText,#chatgpt-mermaid-\_r_r6\_ .labelText>tspan{fill:rgb(237, 237, 237);stroke:none;}#chatgpt-mermaid-\_r_r6\_ .loopText,#chatgpt-mermaid-\_r_r6\_ .loopText>tspan{fill:rgb(237, 237, 237);stroke:none;}#chatgpt-mermaid-\_r_r6\_ .sectionTitle,#chatgpt-mermaid-\_r_r6\_ .sectionTitle>tspan{fill:rgb(237, 237, 237);stroke:none;}#chatgpt-mermaid-\_r_r6\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(255, 255, 255, 0.15);fill:rgba(255, 255, 255, 0.15);}#chatgpt-mermaid-\_r_r6\_ .note{stroke:rgb(217, 163, 55);fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_r6\_ .noteText,#chatgpt-mermaid-\_r_r6\_ .noteText>tspan{fill:rgb(237, 237, 237);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_r6\_ .activation0{fill:rgb(48, 48, 48);stroke:hsl(0, 0%, 8.8235294118%);}#chatgpt-mermaid-\_r_r6\_ .activation1{fill:rgb(48, 48, 48);stroke:hsl(0, 0%, 8.8235294118%);}#chatgpt-mermaid-\_r_r6\_ .activation2{fill:rgb(48, 48, 48);stroke:hsl(0, 0%, 8.8235294118%);}#chatgpt-mermaid-\_r_r6\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_r6\_ .actorPopupMenuPanel{position:absolute;fill:rgb(52, 24, 11);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_r6\_ .actor-man circle,#chatgpt-mermaid-\_r_r6\_ line{fill:rgb(52, 24, 11);stroke-width:2px;}#chatgpt-mermaid-\_r_r6\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_r6\_ .node .neo-node{stroke:rgb(172, 79, 35);}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_r6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_r6\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node .neo-line path{stroke:rgb(172, 79, 35);filter:none;}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_r6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_r6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_r6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_r6\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}New trade restrictionNormalized eventStart investigationResolve affected entitiesSupplier and PO relationshipsResearch authoritative sourcesEvidence and findingsCalculate inventory and cost exposureDeterministic resultsPrepare recommendationStructured recommendationApproval requestApprove actionExecute authorized actionExecution resultVerify outcomeVerification evidenceClose investigation

### **MVP success condition**

A user uploads business data, the system receives an external event, identifies relevant business entities, investigates the situation, calculates the impact, provides cited findings, obtains approval and executes a controlled action.

The complete workflow must be demonstrable, testable and repeatable.

# **14. MVP implementation plan**

Implementation should be organized around working business capabilities, not infrastructure milestones.

The order matters: build the complete business loop first, then expand intelligence and operational sophistication.

## **Phase 0 — Foundation and engineering contracts**

**Objective:** Establish the application foundation and prevent architectural rework.

Deliverables:

- Monorepo structure.
- Docker Compose development environment.
- PostgreSQL schema and migrations.
- FastAPI application.
- Next.js application.
- Temporal development server.
- Authentication and tenant model.
- Structured logging.
- OpenTelemetry instrumentation.
- Configuration and secrets management.
- CI pipeline.
- Dependency and license inventory.
- API contracts.
- Event contracts.
- Domain model documentation.
- Architecture decision records.

Acceptance criteria:

- Entire development environment starts with documented commands.
- Database migrations run from an empty database.
- API and frontend communicate successfully.
- Tenant boundaries are tested.
- CI runs linting, tests and security checks.
- A clean deployment can be reproduced.

## **Phase 1 — Business data foundation**

**Objective:** Establish reliable business context.

Deliverables:

- Supplier import.
- Product import.
- SKU import.
- Purchase-order import.
- Inventory import.
- Shipment import.
- Data normalization.
- Currency and unit normalization.
- Entity resolution.
- Relationship mapping.
- Data-quality reporting.
- Provenance tracking.
- Missing-data detection.

Acceptance criteria:

- Import a representative business dataset.
- Identify duplicate supplier records.
- Match supplier records across datasets.
- Identify unresolved entity matches.
- Preserve original input records.
- Reproduce all normalized records.
- Display business relationships.

## **Phase 2 — Event intelligence**

**Objective:** Connect external signals to internal business context.

Deliverables:

- External source connectors.
- Scheduled ingestion.
- Event normalization.
- Event classification.
- Event deduplication.
- Event correlation.
- Entity extraction.
- Business relevance scoring.
- Watchlists.
- Event timelines.
- Source health monitoring.

Acceptance criteria:

- Ingest a real public event.
- Identify relevant entities.
- Deduplicate repeated source content.
- Match the event to imported business records.
- Trigger an investigation automatically.

## **Phase 3 — Investigation and analytics**

**Objective:** Deliver the core product experience.

Deliverables:

- Temporal investigation workflows.
- Bounded research agent.
- Internal evidence retrieval.
- Document extraction.
- Deterministic calculation engine.
- Financial exposure calculations.
- Inventory coverage calculations.
- Missing-data reporting.
- Evidence registry.
- Structured recommendations.
- Investigation dashboard.

Acceptance criteria:

- An event starts an investigation without user intervention.
- Every material finding has traceable evidence.
- Calculations are independently reproducible.
- Conflicting evidence is visible.
- Missing inputs cannot silently produce misleading results.
- An investigation can resume after worker termination.

## **Phase 4 — ML and prediction**

**Objective:** Add validated predictive capabilities.

Deliverables:

- Historical data preparation.
- Feature engineering.
- Dataset validation.
- Initial predictive model.
- MLflow experiment tracking.
- Temporal model evaluation.
- Model registry.
- Batch inference.
- Prediction provenance.
- Evidently monitoring.
- Model promotion and rollback.

Acceptance criteria:

- At least one model outperforms a documented baseline on an appropriate temporal holdout.
- Metrics include precision, recall and calibration.
- Model predictions are reproducible from recorded model and feature versions.
- Unavailable or invalid features produce an explicit failure or limited prediction.
- A candidate model cannot become active without approval.

## **Phase 5 — Sandbox and execution**

**Objective:** Enable isolated computational workloads and controlled actions.

Deliverables:

- Docker job scheduler.
- Approved image registry.
- Container resource limits.
- Network restrictions.
- Temporary filesystem.
- Execution logs.
- Artifact persistence.
- Human approval interface.
- Action executor.
- External action reconciliation.
- Verification agent.

Acceptance criteria:

- A sandbox job runs successfully.
- A failed job produces diagnostic logs.
- Containers are cleaned up.
- Resource limits are enforced.
- Unauthorized actions are rejected.
- Duplicate execution requests do not create duplicate business actions.
- An approved action is independently verified.

## **Phase 6 — Continuous operations**

**Objective:** Make the system proactive and operationally maintainable.

Deliverables:

- Continuous source monitoring.
- Event correlation.
- Investigation reopening.
- Proactive notifications.
- Retry and recovery policies.
- Dead-letter handling.
- Cost dashboards.
- Operational dashboards.
- Backup and restoration.
- Incident runbooks.
- User and organization administration.

Acceptance criteria:

- The platform operates through a sustained test period.
- Transient failures recover within defined limits.
- Permanent failures escalate.
- No accepted events silently disappear.
- Operating costs can be attributed to investigations and actions.
- Backup restoration is demonstrated.

## **Proposed milestone sequence**

1. **Foundation**

   Must complete first

   Infrastructure, domain model, APIs, tenant isolation and observability.
2. **End-to-end business intelligence**

   Ingestion → context → investigation → calculations → recommendation.
3. **Predictive intelligence**

   Historical dataset, trained model, evaluation and inference.
4. **Controlled execution**

   Sandbox, approval, external actions and verification.
5. **Production hardening**

   Recovery, monitoring, cost optimization, security and deployment.

**Delivery rule:** Each milestone must produce a demonstrable, tested capability. Do not spend weeks building infrastructure without a working business workflow.

# **15. Testing and quality strategy**

Testing is not just unit tests for Python functions. The product needs verification at several levels.

## **15.1 Test layers**

| Layer       | Test coverage                                     |
| ----------- | ------------------------------------------------- |
| Unit        | Business rules, calculations, schemas             |
| Integration | Database, APIs, connectors                        |
| Contract    | Event and API schemas                             |
| Workflow    | Temporal state transitions and recovery           |
| Agent       | Tool selection, evidence use, structured outputs  |
| ML          | Data leakage, temporal evaluation, calibration    |
| Sandbox     | Isolation, resource limits and cleanup            |
| Security    | Tenant isolation, authorization, injection        |
| E2E         | Complete event-to-action workflow                 |
| Chaos       | Worker failures, API outages and partial failures |

## **15.2 Golden evaluation suite**

Create a version-controlled set of realistic investigation scenarios.

Initial suite: 30–50 scenarios.

Examples:

- Valid trade restriction with affected supplier.
- Irrelevant geopolitical announcement.
- Supplier with multiple locations.
- Duplicate event from different sources.
- Missing inventory records.
- Conflicting supplier identities.
- Incorrect currency.
- Outdated financial information.
- False-positive entity match.
- Conflicting news reports.
- LLM provider unavailable.
- Invalid agent tool call.
- Database interruption.
- Worker crash during investigation.
- Duplicate approval request.
- Failed supplier communication.
- Supplier response contradicting earlier evidence.
- New evidence invalidating an earlier recommendation.

### **Evaluation dimensions**

| Dimension              | Measurement                        |
| ---------------------- | ---------------------------------- |
| Event classification   | Precision and recall               |
| Entity resolution      | Precision and recall               |
| Evidence retrieval     | Recall\@K and relevance            |
| Evidence grounding     | Supported-claim rate               |
| Calculation accuracy   | Exact expected output              |
| Recommendation quality | Expert-reviewed rubric             |
| ML performance         | Appropriate predictive metrics     |
| Recovery               | Successful recovery and escalation |
| Execution safety       | Unauthorized action prevention     |

For agent evaluations, distinguish between factual correctness, tool correctness and business decision quality. A fluent explanation is not proof of a correct investigation.

## **15.3 Required end-to-end acceptance test**

One complete automated test should:

1. Load a synthetic business dataset.
2. Insert an external event fixture.
3. Trigger event processing.
4. Resolve affected suppliers.
5. Retrieve supporting evidence.
6. Calculate inventory and financial exposure.
7. Generate a recommendation.
8. Request human approval.
9. Approve a specific action.
10. Execute against a mocked external integration.
11. Verify the result.
12. Inspect the audit trail.

The test must also simulate failures during execution and verify safe recovery.

# **16. Free and open-source operating strategy**

The product should have no mandatory proprietary software dependency.

However, software licensing, model licensing, data licensing and hosting costs are separate concerns.

## **16.1 Licensing policy**

Preferred licenses:

- MIT.
- Apache 2.0.
- BSD.
- PostgreSQL License.

Conditional acceptance:

- AGPL.
- GPL.
- Source-available licenses.
- Commercially licensed dependencies.

These require explicit legal and architectural review rather than automatic acceptance or rejection.

For example, Temporal Server's repository identifies its license as MIT, and MLflow supports self-hosting under Apache 2.0.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1

&#x20;Evidently's core framework is Apache 2.0.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.evidentlyai.com\&sz=32)

Documentation+1



### **Mandatory supply-chain controls**

- Generate an SBOM.
- Scan dependencies.
- Track transitive licenses.
- Pin dependency versions.
- Scan container images.
- Maintain third-party notices.
- Record license exceptions.
- Review model-weight licenses.
- Review external dataset terms.
- Recheck licenses before upgrades.

## **16.2 Local development deployment**

The initial development stack should run using Docker Compose.

Suggested services:

```plaintext
tradeshock/
├── apps/
│   ├── web/
│   └── api/
├── workers/
│   ├── ingestion/
│   ├── investigation/
│   ├── ml/
│   └── execution/
├── domain/
│   ├── entities/
│   ├── events/
│   ├── investigations/
│   ├── analytics/
│   ├── policies/
│   └── actions/
├── intelligence/
│   ├── agents/
│   ├── retrieval/
│   ├── evaluation/
│   └── models/
├── sandbox/
│   ├── scheduler/
│   ├── images/
│   └── policies/
├── infrastructure/
│   ├── docker/
│   ├── temporal/
│   ├── monitoring/
│   └── database/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── workflows/
│   ├── security/
│   └── e2e/
├── docs/
│   ├── architecture/
│   ├── adr/
│   ├── api/
│   ├── operations/
│   ├── security/
│   └── runbooks/
├── docker-compose.yml
├── .env.example
└── README.md
```

This is a proposed logical structure, not a mandate to create a separate deployable service for every directory.

# **17. Explicit non-goals and scope protection**

The following must not creep into the initial release.

| Feature                             | Decision               |
| ----------------------------------- | ---------------------- |
| Generic CRM agent                   | Excluded               |
| Generic sales automation            | Excluded               |
| Voice AI                            | Excluded               |
| Full ERP replacement                | Excluded               |
| Autonomous purchasing               | Excluded               |
| Autonomous payments                 | Excluded               |
| Autonomous supplier switching       | Excluded               |
| General-purpose code execution      | Excluded               |
| Custom foundation model training    | Excluded               |
| Multi-agent swarm architecture      | Excluded               |
| Kafka from day one                  | Deferred               |
| Kubernetes from day one             | Deferred               |
| Full graph database                 | Deferred               |
| Predictive geopolitical forecasting | Excluded initially     |
| SOC 2 certification                 | Not an MVP requirement |
| Global real-time data coverage      | Deferred               |

The system should be extensible without requiring these capabilities.

# **18. Product risks and mitigation**

| Risk                              | Severity | Mitigation                                                                   |
| --------------------------------- | -------- | ---------------------------------------------------------------------------- |
| Incomplete customer data          | Critical | Data-quality scoring and explicit missingness                                |
| Poor entity resolution            | High     | Confidence thresholds and human verification                                 |
| Unreliable external sources       | High     | Source ranking and cross-source verification                                 |
| Hallucinated conclusions          | Critical | Evidence validation and deterministic controls                               |
| ML model lacks useful labels      | High     | Start with historical validation and synthetic fixtures for engineering only |
| Excessive false-positive alerts   | High     | Relevance thresholds and feedback                                            |
| Expensive investigations          | High     | Execution budgets and model routing                                          |
| Unreliable external actions       | Critical | Approval, idempotency and reconciliation                                     |
| Prompt injection                  | Critical | Untrusted-input handling and restricted tools                                |
| Sandbox escape                    | Critical | Restricted runtime and stronger isolation for hostile workloads              |
| Excessive architecture complexity | High     | Modular monolith and measured scaling                                        |
| Insufficient market demand        | Critical | Customer discovery and pilot validation                                      |

## **18.1 Particularly important ML risk**

Synthetic data can demonstrate that a pipeline works. It cannot establish that a model predicts real supplier disruptions.

Do not publish model accuracy or predictive capability based exclusively on synthetic data.

The product must distinguish:

- Demonstration model.
- Research model.
- Experimentally validated model.
- Production-approved model.

# **19. Product analytics and success metrics**

There are two different kinds of success to measure.

## **Product success**

| Metric                                    | Desired direction |
| ----------------------------------------- | ----------------- |
| Time from event to relevant investigation | Decrease          |
| Investigation completion rate             | Increase          |
| Manual investigation time                 | Decrease          |
| Evidence completeness                     | Increase          |
| False-positive rate                       | Decrease          |
| Human review time                         | Decrease          |
| Approved action completion                | Increase          |
| Outcome verification rate                 | Increase          |

## **Engineering success**

| Metric                           | Desired direction |
| -------------------------------- | ----------------- |
| Failed event ingestion           | Decrease          |
| Duplicate actions                | Zero              |
| Workflow recovery rate           | Increase          |
| Unhandled exceptions             | Decrease          |
| Cost per completed investigation | Decrease          |
| Mean time to recovery            | Decrease          |
| Model performance drift          | Detect earlier    |
| Sandbox resource waste           | Decrease          |
| Deployment reproducibility       | Increase          |

## **Commercial success**

- Number of businesses willing to pilot.
- Percentage of pilots reaching recurring use.
- Implementation time per customer.
- Cost to onboard a customer.
- Verified customer value.
- Monthly infrastructure and data costs.
- Gross margin per customer.

No commercial success target should be declared achieved before actual customer evidence exists.

# **20. Required project documentation and artifacts**

This is a mandatory part of delivery, not optional documentation cleanup.

The finished repository must contain:

**Product documentation**

- PRD
- Product scope and non-goals
- User personas and use cases
- User journey diagrams
- Acceptance criteria
- Product metrics

**Architecture documentation**

- System architecture diagram
- Domain model / ERD
- Event-driven architecture diagram
- Sequence diagrams
- State machines
- ADRs
- API specifications
- Event contracts

**AI and ML documentation**

- Agent specifications
- Tool contracts
- Prompt and policy versioning
- RAG evaluation methodology
- Dataset documentation
- Feature definitions
- Model cards
- Training and evaluation reports
- Model promotion procedure

**Operations and security**

- Threat model
- Permission matrix
- Data retention policy
- SBOM and license inventory
- Docker sandbox security policy
- Deployment guide
- Backup and recovery guide
- Incident runbooks
- Monitoring and alerting guide

**Demonstration and proof**

- Seeded demonstration dataset
- Reproducible end-to-end scenario
- Test reports
- Failure injection results
- ML evaluation report
- Performance benchmarks
- Cost-per-investigation report
- Demo video
- Architecture walkthrough

# **21. Definition of done**

The MVP is complete only when all of the following are true:

1. A business can import its supplier, product, purchase-order and inventory data.
2. The platform can continuously receive selected external events.
3. Events can be matched against actual business context.
4. An event can automatically initiate an investigation.
5. The investigation can retrieve evidence from multiple sources.
6. Financial and operational impacts are calculated deterministically.
7. Missing information and uncertainty are explicitly represented.
8. At least one ML model has been trained and evaluated against a meaningful baseline using appropriate data.
9. Users can simulate alternative scenarios.
10. Recommendations have traceable supporting evidence.
11. Consequential actions require explicit authorization.
12. Authorized actions can be executed and independently verified.
13. Workflows survive worker restarts and transient failures.
14. Docker sandbox workloads execute within enforced restrictions.
15. The system has observable execution costs and operational health.
16. The entire application can be deployed using documented infrastructure.
17. A complete end-to-end demonstration can be reproduced from a clean environment.
18. All material claims in the demonstration are supported by actual test evidence.

# **22. Final architectural decisions**

These are the decisions I would freeze for the first implementation.

| Decision                   | Selected approach                              |
| -------------------------- | ---------------------------------------------- |
| Architecture               | Modular monolith                               |
| Primary backend            | FastAPI                                        |
| Frontend                   | Next.js                                        |
| Primary database           | PostgreSQL                                     |
| Vector retrieval           | pgvector                                       |
| Workflow durability        | Temporal                                       |
| Initial event transport    | PostgreSQL inbox/outbox                        |
| Agent execution            | Bounded PydanticAI capabilities                |
| Business analytics         | Python + SQL                                   |
| ML                         | scikit-learn + XGBoost                         |
| Experiment tracking        | MLflow                                         |
| ML monitoring              | Evidently                                      |
| Execution sandbox          | Docker                                         |
| Stronger sandbox isolation | gVisor when justified                          |
| Observability              | OpenTelemetry + Prometheus + Grafana           |
| Object storage             | SeaweedFS                                      |
| Deployment                 | Docker Compose initially                       |
| Model inference            | Provider abstraction; local and hosted options |
| Data architecture          | Relational source of truth + vector retrieval  |
| Execution permissions      | External policy engine + human approval        |

### **Deferred architecture decisions**

Do not freeze these until evidence justifies them:

- Kafka versus another durable event broker.
- Dedicated graph database.
- Kubernetes.
- Distributed microservices.
- Feature store.
- Dedicated model-serving infrastructure.
- Multi-region deployment.
- Advanced autonomous action policies.

# **23. Final product vision**

[The Executive Interface: Translating AI Telemetry into C-Level Decisions | Datalaria](https://images.openai.com/static-rsc-4/qL2CZvVhhD9mqn9p3vui0OfIJ2RIT88a56KCMsG3T6go5XWLkb8Q-Yqu8kburSZLh48hpl8HPMO7L4qYAxNlvNrQhC5fIXQR4415p78fCKDP7pI3SNfGLn6GEvUeAWpHhcD74nCIPGrsFsow1_aq1FVGFTaquCndbWxVejE3JW4?purpose=inline)

[datalaria.com](https://datalaria.com/en/posts/obs_part7_executive_dashboard/?utm_source=chatgpt.com)

# **TradeShock**

PROACTIVE BUSINESS DECISION INTELLIGENCE

**Understand what is changing. Discover what it means. Decide what to do. Verify what happened.**

TradeShock is a continuously operating business intelligence and execution platform combining:

- Event-driven intelligence.
- Context-aware knowledge retrieval.
- Bounded autonomous investigations.
- Deterministic business analytics.
- Real predictive ML.
- Scenario simulation.
- Human-supervised execution.
- Isolated computational workloads.
- Self-recovering workflows.
- Verifiable business outcomes.

## **The actual engineering ambition**

The goal is not to build another multi-agent framework or a collection of connected APIs.

It is to build a complete, reusable business intelligence and operational decision system that can:

1. Observe the world.
2. Understand a particular business.
3. Detect meaningful changes.
4. Investigate independently.
5. Quantify consequences.
6. Predict where appropriate.
7. Recommend actions.
8. Obtain authorization.
9. Execute safely.
10. Verify outcomes.
11. Learn from validated feedback.

The same underlying architecture should eventually support additional operational domains without rebuilding the entire platform.

**One final constraint:** Build one excellent, demonstrable business problem solution before attempting to generalize the engine. The reusable platform should emerge from working domain logic, not precede it.

This PRD is the product and engineering baseline. Any change to scope, autonomy, data handling or architecture should be documented as a deliberate decision rather than silently expanding the implementation.
