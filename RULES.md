# Topic Classification Rules

Rules in this file are loaded by `topic_agent.py` at runtime.
Add, remove, or edit rules here — re-run `topic_agent.py` to apply.

---

## Valid Topics

These are the only topics the agent may assign (plus Miscellaneous):

- Active Networks
- ATM Networks
- Link and Physical Layer
- Optical Networks
- Measurement & Troubleshooting
- Routing, BGP, and Routing Security
- Software-Defined Networking
- Video Streaming
- RDMA
- TCP and Congestion Control
- Programmable Switches
- CDN & Web
- Packet Classification and Processing
- Sketches
- Security & Privacy
- P2P & Overlay
- Network Virtualization
- Mobile, Wireless, and Cellular
- AI/ML for Networking
- Networking for AI/ML
- Multicast and Anycast
- Datacenter Networking
- Network Architecture
- Satellite Networks
- Quantum Networks
- Testing & Verification
- Miscellaneous

---

## Exclusions

- **Exclude poster papers**: any paper whose title contains the word "poster" (case-insensitive) → return topic `EXCLUDE`.
- **Exclude proceedings entries**: any paper whose title starts with "Proceedings" or matches a bare conference name (e.g. "SIGCOMM 2003, …") → return topic `EXCLUDE`. These are metadata entries, not research papers.

---

## Temporal Constraints

Rules of the form: topic X cannot be assigned to papers published before year Y.
These constraints apply to **all** assigned topics, not just the primary one.

- `Software-Defined Networking`: not before **2008**
  - Reason: OpenFlow/SDN did not exist before Casado et al. (Ethane, SIGCOMM 2007) and McKeown et al. (OpenFlow, CCR 2008). Pre-2008 papers labelled SDN are almost certainly about protocol software stacks or active networks.

- `Programmable Switches`: not before **2013**
  - Reason: The RMT / reconfigurable match-action architecture ("Forwarding Metamorphosis", Bosshart et al., SIGCOMM 2013) is the direct precursor to P4 (SIGCOMM 2014) and defines this topic. Papers before 2013 that mention "programmable" refer to active networks or software routers, not RMT/P4-style data-plane programmability.

- `Datacenter Networking`: not before **2008**
  - Reason: Datacenter networking as a distinct area emerged with Fat-Tree (SIGCOMM 2008) and VL2 (SIGCOMM 2009). Earlier papers on transport protocols or general architecture are not datacenter papers.

- `RDMA`: not before **2010**
  - Reason: Datacenter RDMA (RoCE, iWARP at scale) emerged around 2010. Earlier RDMA papers are about HPC interconnects.

---

## Keyword-Based Inference Rules

Apply these strictly before falling back to general reasoning. When in doubt, apply the rule.

### Link and Physical Layer
- `Link and Physical Layer` covers MAC protocols, framing, link-layer error control, and physical-layer communication research — primarily from the 1990s when these were active SIGCOMM topics.
- If the title contains **medium access**, **MAC protocol**, **token ring**, **token bus**, **FDDI**, **frame relay**, **ARQ**, **data link control**, **DLC**, **link access**, **framing**, **frame stripping**, **multiplexing** (in a link/channel context), **burst erasure**, **error correction code** (in a link context), or **wireless MAC** → `Link and Physical Layer`
  - Examples: "The LAMS-DLC ARQ Protocol", "Frame Content Independent Stripping", "Link Access Blocking in Very Large Multi-Media Networks"
- Papers about **FDDI** may belong to either `ATM Networks` (if comparing or integrating with ATM) or `Link and Physical Layer` (if solely about the FDDI ring protocol).
- Papers about **multiplexing** at the channel/circuit level (TDM, statistical mux, WDM) → `Link and Physical Layer` (possibly also `ATM Networks` or `Optical Networks`)
- Papers about **wireless MAC** (802.11, CSMA, TDMA scheduling at the link layer) from the 1990s → `Link and Physical Layer`; from 2000s onward these fit better in `Mobile, Wireless, and Cellular`.

### ATM Networks
- `ATM Networks` covers Asynchronous Transfer Mode and the related 1990s cell-switching ecosystem.
- If the title contains **ATM**, **asynchronous transfer mode**, **ATM switch**, **ATM network**, **cell relay**, **cell switching**, **FDDI**, **virtual circuit** (in a pre-2000 paper), or **statistical multiplex** (in a cell-network context) → `ATM Networks`
  - Examples: "Gauss: A Simple High Performance Switch Architecture for ATM", "Design of an ATM-FDDI Gateway", "Fairisle: An ATM Network for the Local Area"
- ATM papers that are specifically about **congestion/flow control in ATM** (e.g. credit-based flow control, rate-based flow control for ATM) → both `ATM Networks` and `TCP and Congestion Control`
- ATM papers that are specifically about **cell scheduling, priority scheduling in ATM** → both `ATM Networks` and `Packet Classification and Processing`
- ATM papers that are about **IP-over-ATM integration** → `ATM Networks` (possibly also `Routing, BGP, and Routing Security`)

### Routing, BGP, and Routing Security
- This topic covers: BGP, inter-domain routing, intra-domain routing protocols (OSPF, IS-IS), routing policy, traffic engineering on WANs, prefix hijacking, route security, internet peering and interconnection, scalable Ethernet routing for large networks.
- If the title contains **BGP**, **OSPF**, **IS-IS**, **prefix hijacking**, **route hijack**, **ARTEMIS**, **BGPsec**, **RPKI**, **interdomain**, **inter-domain** → `Routing, BGP, and Routing Security`
- If the title contains **BGP** and a security word (**hijack**, **security**, **attack**, **mitigation**, **detection**) → both `Routing, BGP, and Routing Security` and `Security & Privacy`
- If the title contains **internet peering**, **public option** (in a networking/routing context), or **internet interconnection** → `Routing, BGP, and Routing Security`
  - Example: "A Public Option for the Core" → `Routing, BGP, and Routing Security`
- Papers about **scalable Ethernet routing** for large enterprises or campus networks → `Routing, BGP, and Routing Security` (not Datacenter Networking)
  - Example: "Floodless in Seattle" → `Routing, BGP, and Routing Security`

### Software-Defined Networking
- If the title contains **OpenFlow** → `Software-Defined Networking`

### Programmable Switches
- If the title contains **P4**, **RMT**, or **switch code generation** → `Programmable Switches`

### Security & Privacy
- If the title contains **persona**, **deanonymiz**, **anonymiz**, **privacy**, **de-anonymiz** → `Security & Privacy`

### Mobile, Wireless, and Cellular (keyword rules)
- If the title contains **software radio** or **software-defined radio** → `Mobile, Wireless, and Cellular`
  - Reason: software radio is a wireless technology, not SDN.
- This topic now covers all wireless and mobile research: WiFi/802.11, interference management, MIMO, beamforming, spectrum, cellular (3G/4G/5G), mobile networking, backscatter, and IoT wireless.

### Packet Classification and Processing
- If the title contains **software router** → `Packet Classification and Processing`
  - Reason: software routers are about packet processing, not SDN.
- If the title contains **router buffer**, **buffer sizing**, or **protocol processing** → `Packet Classification and Processing`
  - Router buffer sizing is a router architecture/design problem, not a congestion control algorithm; classify here even when combined with throughput analysis.
  - High-speed protocol processing (e.g. "at Gbps rates") is about implementation efficiency, not transport behavior; use `Packet Classification and Processing`, not `TCP and Congestion Control`.

### Sketches
- If the title contains **sketch**, **SketchVisor**, **NitroSketch**, or **data plane measurement sketch** → `Sketches`
  - Reason: sketching algorithms for network measurement are a distinct research area.

### Measurement & Troubleshooting
- If the title contains **root cause**, **troubleshoot**, **fault localization**, **diagnosis**, or **anomaly detection** → `Measurement & Troubleshooting`

### Multicast and Anycast
- This topic covers multicast routing, reliable multicast, anycast addressing, and anycast routing.
- If the title contains **anycast** → `Multicast and Anycast`
- If the title contains **multicast** → `Multicast and Anycast`

### Datacenter Networking
- If the title contains **datacenter topology**, **data center topology**, **datacenter fabric**, **data center fabric**, **fat tree**, **jellyfish**, **optical circuit switch**, **free space optic**, **reconfigurable datacenter**, or **firefly** → `Datacenter Networking`
- `Datacenter Networking` covers all research set *inside* a datacenter: topology, transport, fabric, scheduling, RDMA at datacenter scale, optical switching, wireless datacenter links.
- The old NMF label `Datacenter Transport` maps to `Datacenter Networking` — treat them as the same topic.

### Network Virtualization
- **VPN papers do not belong here.** Route them to `Security & Privacy` (privacy/encryption focus) or `Routing, BGP, and Routing Security` (connectivity/overlay focus).
- `Network Virtualization` = virtualizing the network infrastructure itself: NFV, network slicing, virtual switches (OVS), hypervisor networking, VM/container networking.

### Networking for AI/ML
- If the title contains **CXL**, **NVLink**, **GPU network**, **collective communication**, **AllReduce**, **model parallel**, **LLM serving**, **CCL**, or **parameter server** → `Networking for AI/ML`
- Papers about scheduling or resource management *specifically for* ML training/inference clusters → `Networking for AI/ML`
  - Examples: ResCCL, SyCCL, and similar collective-communication or GPU-cluster scheduling papers.

### AI/ML for Networking
- If the title contains **deep learning**, **reinforcement learning**, **neural network**, or **machine learning** combined with a networking context → `AI/ML for Networking`
- If the title contains **intent-driven**, **intent-based**, or **multi-agent LLM** combined with network management → `AI/ML for Networking`
  - Example: "Intent-Driven Network Management with Multi-Agent LLMs" → `AI/ML for Networking`
  - Reason: LLM-driven network management is AI/ML applied to networking, not resource management.

### Network Architecture
- `Network Architecture` covers papers about **internet design philosophy**, **future internet architecture**, **clean-slate network design**, **identifier/locator separation**, **naming architectures**, **protocol stack evolution**, and **architectural principles** for the internet.
- If the title contains **evolvable internet**, **future internet architecture**, **clean-slate**, **knowledge plane**, **internet identifiers**, **identifier.*locator**, **hourglass architecture**, **internet architecture**, **tussle in cyberspace**, **axiomatic basis**, **data-oriented.*network**, **accountable internet**, **next generation.*internet**, **internet of ideas** → `Network Architecture`
  - Examples: "Tussle in cyberspace: defining tomorrow's internet", "A knowledge plane for the internet", "A data-oriented (and beyond) network architecture", "Towards an evolvable internet architecture", "An axiomatic basis for communication"
- Papers about **internet naming** at an architectural level (naming hierarchies, identifier frameworks, not DNS operations) → `Network Architecture`
- Papers about **protocol stack** evolution, **hourglass model**, or **layering design** → `Network Architecture`
- Papers about **delay-tolerant networking (DTN)** architecture → `Network Architecture` (possibly also `Routing, BGP, and Routing Security`)
- Papers about **network architecture for specific deployments** (edge, next-gen backbone) → `Network Architecture`
- Do NOT assign `Network Architecture` to:
  - Specific routing protocol papers (BGP, OSPF, IS-IS) → `Routing, BGP, and Routing Security`
  - SDN architecture papers → `Software-Defined Networking`
  - Datacenter network topology papers → `Datacenter Networking`

### Satellite Networks
- If the title contains **satellite**, **LEO**, **low-earth orbit**, **low earth orbit**, **MEO**, **GEO**, **non-terrestrial**, **starlink**, **cubesat**, **orbital** → `Satellite Networks`
- Satellite image delivery, satellite backhaul, LEO constellation networking → `Satellite Networks`
  - Example: "DeepSpace: Super Resolution Powered Efficient and Reliable Satellite Image Data Acquisition" → `Satellite Networks`
- Papers about satellite-based internet (Starlink, OneWeb) → `Satellite Networks` (may also get `Routing, BGP, and Routing Security` for inter-satellite routing papers)

### Quantum Networks
- If the title contains **quantum**, **entanglement**, **qubit**, **QKD**, **quantum key distribution**, **quantum communication**, **quantum repeater**, or **quantum internet** → `Quantum Networks`
  - Example: "Concurrent Entanglement Routing for Quantum Networks: Model and Designs" → `Quantum Networks`
- Quantum networking papers may also get `Routing, BGP, and Routing Security` when the paper is specifically about routing algorithms for quantum networks.

### Testing & Verification
- If the title contains **verification**, **verif**, **conformance**, **model checking**, **model-checking**, **formal verification**, **formal method**, **reachability**, **test generation**, **protocol testing**, or **network verification** → `Testing & Verification`
  - Examples: VeriFlow, Header Space Analysis, Minesweeper, Bagpipe, ERA, Kinetic
  - Papers about BGP correctness/safety → both `Routing, BGP, and Routing Security` and `Testing & Verification`
  - Papers about SDN program verification → `Software-Defined Networking` and `Testing & Verification`
  - Papers about P4/data-plane verification → `Programmable Switches` and `Testing & Verification`

---

## Anti-Pattern Rules (things that are NOT a given topic)

### NOT Testing & Verification
- Papers about **network emulation testbeds** or **experimental infrastructure** (VINI, Mininet, PlanetLab, Emulab, ModelNet) → `Miscellaneous`. These platforms enable experiments but are not about formal verification or conformance testing.
  - Example: "In VINI veritas: realistic and controlled network experimentation" → `Miscellaneous`
- Papers about **replay/reproducibility of experiments** → `Miscellaneous`, not Testing & Verification.
- `Testing & Verification` = formal methods, model checking, reachability analysis, conformance testing of protocol specifications, data-plane verification (e.g. Header Space Analysis, VeriFlow, Minesweeper, p4v).

### NOT Programmable Switches
- Papers about **programmable hardware** or **FPGA-based platforms** from **before 2013** → `Packet Classification and Processing` or `Active Networks`.
  - Example: "SwitchBlade: a platform for rapid deployment of network protocols on programmable hardware" (2010) → `Packet Classification and Processing`
  - Reason: the Programmable Switches topic is anchored to RMT-style reconfigurable match-action pipelines (2013+) and P4 (2014+).
  - **Exception:** "Forwarding Metamorphosis" (RMT, 2013) IS the anchor for this topic → `Programmable Switches`. The RMT keyword rule takes precedence for this paper.

### NOT Video Streaming
- Papers about **metasurface**, **reconfigurable intelligent surface (RIS)**, **over-the-air computing**, **over-the-air AI**, **physical neural network**, **beamforming**, **IRS** → `Mobile, Wireless, and Cellular` (possibly also `AI/ML for Networking`), not Video Streaming.
  - Example: "Enabling Over-the-Air AI for Edge Computing via Metasurface-Driven Physical Neural Networks" → `Mobile, Wireless, and Cellular`
  - Reason: NMF T07 (Video Streaming) picks up "neural" and "super resolution" keywords, but metasurface/over-the-air papers are fundamentally wireless research.
- Papers about **video analytics**, **video inference pipelines**, **on-camera filtering**, **smart city cameras**, **frame sampling for ML inference** → `AI/ML for Networking`, not Video Streaming.
  - Example: "Chameleon: scalable adaptation of video analytics" → `AI/ML for Networking`
  - Example: "Reducto: On-Camera Filtering for Resource-Efficient Real-Time Video Analytics" → `AI/ML for Networking`
  - Distinction: video *streaming* (delivery, ABR, QoE, codec) vs video *analytics* (inference, model adaptation, smart cameras).

### NOT TCP and Congestion Control
- **Service chaining / NFV papers** that use TCP as an underlying transport → `Network Virtualization`. The contribution is the chaining/virtualization, not TCP itself.
  - Example: "Dynamic Service Chaining with Dysco" → `Network Virtualization`
- **Adaptive bitrate (ABR) video streaming algorithms** that build on top of HTTP/TCP → `Video Streaming`. The contribution is video delivery, not congestion control.
  - Example: "A Control-Theoretic Approach for Dynamic Adaptive Video Streaming over HTTP" → `Video Streaming`
- **NFV papers with customized TCP stacks** → `Network Virtualization`. The TCP customization is an implementation detail, not the topic.
  - Example: "Microboxes: high performance NFV with customizable, asynchronous TCP stacks" → `Network Virtualization`
- **Wireless MAC-layer** contention/scheduling papers → `Mobile, Wireless, and Cellular`. MAC contention windows (802.11 CW) are not TCP congestion.
- **SIP / VoIP signaling overload** papers → `Miscellaneous`. Backpressure in SIP is not TCP congestion control.
- **Queue scheduling algorithms** (GPS, WFQ, DRR, service curves) → `Packet Classification and Processing`. Scheduling at the queue level is distinct from end-to-end congestion control.
- **Protocol conformance testing** papers (even when the tested protocol is TCP) → `Testing & Verification`. The subject is the testing methodology, not TCP.
  - Example: "Rigorous specification and conformance testing techniques for network protocols, as applied to TCP" → `Testing & Verification`
- **Rate limiting in cloud/datacenter contexts** without end-to-end CC focus → `Datacenter Networking`.

### NOT Software-Defined Networking
- Papers about **protocol implementation**, **protocol software**, **software support for networking**, **communication processor**, **outboard buffering**, **protocol layering**, **stub compiler** → `Packet Classification and Processing` or `Miscellaneous`. These are about software protocol stacks, not SDN control planes.
- Papers about **broadband** → NOT SDN. Use `TCP and Congestion Control` or `Mobile, Wireless, and Cellular`.
- Papers about **fair queueing**, **deficit round robin**, **weighted fair queueing**, **WFQ**, **DRR** → `TCP and Congestion Control` or `Packet Classification and Processing`, not SDN.
- Papers about **key graphs**, **secure group communication**, **group key management** → `Security & Privacy`, not SDN.
- Papers about **checksum**, **CRC**, **MD5**, **hash function** in a networking context → `Packet Classification and Processing` or `Miscellaneous`, not SDN.
- Papers about **feedback flow control**, **flow control** in a congestion context → `TCP and Congestion Control`, not SDN or Miscellaneous.

### NOT Datacenter Networking
- Papers about **internet architecture**, **evolvable internet**, **future internet**, **clean slate**, **internet identifiers**, **identifier/locator separation** → `Routing, BGP, and Routing Security` or `Miscellaneous`.
- Papers about **AIP**, **LISP** (internet-scale), **HIP**, **i3**, **DOA** → `Routing, BGP, and Routing Security` or `Miscellaneous`.
- Papers about general **transport protocol** design or **protocol layering** without explicit datacenter context → `TCP and Congestion Control` or `Miscellaneous`.
- Papers about **Ethernet bridging**, **spanning tree** from before 2008 → `Routing, BGP, and Routing Security`.
- Papers about **tussle**, **internet governance**, **network neutrality**, **internet economics** → `Miscellaneous`.
- Papers about **scalable Ethernet** or **floodless** routing for **enterprise** or **campus** networks → `Routing, BGP, and Routing Security`. Enterprise ≠ datacenter.
  - Example: "Floodless in Seattle: A Scalable Ethernet Architecture for Large Enterprises" → NOT Datacenter Networking.

### NOT Multicast and Anycast
- `Multicast and Anycast` = papers about multicast routing protocols, reliable multicast delivery, multicast trees, anycast addressing, or anycast-based services. "Reliable" or "scalable" alone in a title does NOT imply Multicast.
- Papers about **satellite** → `Satellite Networks`, not Multicast and Anycast.
- Papers about **quantum** networks → `Quantum Networks`, not Multicast and Anycast.
- Papers about **certificate revocation**, **PKI**, **revocation**, **DNS security**, **DNSSEC** → `Security & Privacy` (or `Routing, BGP, and Routing Security` for DNS/BGP overlap), not Multicast and Anycast.
  - Example: "Reliable and Decentralized Certificate Revocation via DNS: The Case for RevDNS" → `Security & Privacy`
- Papers about **next-generation network deployment**, **network architecture evolution**, **future internet** → `Miscellaneous`, not Multicast and Anycast.
  - Example: "Scaling SCIERA: A Journey Through the Deployment of a Next-generation Network" → `Miscellaneous`

### ICN / NDN / Content-Centric Networking
- Papers about **Named Data Networking (NDN)**, **Information-Centric Networking (ICN)**, **content-centric networking (CCN)** are often routed to `Routing, BGP, and Routing Security` by NMF (routing vocabulary). Use these refined rules instead:
  - Papers about **ICN/NDN forwarding at high speed**, **FIB design for NDN**, **packet processing for ICN** → `Packet Classification and Processing`
    - Example: "Named data networking on a router: forwarding at 20Gbps and beyond" → `Packet Classification and Processing`
  - Papers about **ICN/NDN caching**, **content placement**, **CDN-style content delivery via ICN** → `CDN & Web`
    - Examples: "Collaborative caching based on hash-routing for ICN", "Topology-aware content-centric networking" → `CDN & Web`
  - Papers about **NDN transport**, **NDN interest aggregation**, **consumer-driven transport in ICN** → `TCP and Congestion Control`
    - Example: "Interest set mechanism to improve the transport of named data networking" → `TCP and Congestion Control`
  - Papers about **ICN architecture**, **ICN naming schemes**, **future internet using ICN** → `Routing, BGP, and Routing Security` or `Miscellaneous`

### NOT Mobile, Wireless, and Cellular
- Papers about **multimedia networks**, **multi-media** (in the context of QoS or streaming) → `Video Streaming`, `Multicast and Anycast`, or `Miscellaneous`. The "multi-media" label triggered Cellular & Radio in the NMF due to shared vocabulary; do not assign mobile/cellular.
- Papers about **directory services**, **naming**, **internet directory** → `Miscellaneous`, not Mobile.
- Papers about **high-speed** or **long-haul** communication protocols (not cellular radio) → `TCP and Congestion Control` or `Miscellaneous`.
- Papers about **multiple access protocols** in a LAN/WAN context (not cellular) → `Packet Classification and Processing` or `Miscellaneous`.
- `Mobile, Wireless, and Cellular` = mobile networking, cellular (3G/4G/5G), WiFi/802.11, interference management, MIMO, spectrum research, backscatter, IoT wireless. Satellite is its own topic (`Satellite Networks`).

---

## Semantic Rules

- `Miscellaneous` is always valid. Use it when no topic above is a strong fit — do not force a poor fit.
- Assign multiple topics only when the paper's *central contribution* genuinely spans both areas.
- `Networking for AI/ML` = network designed/optimized *to serve* AI/ML workloads (training clusters, inference, GPU interconnects, collective comms).
- `AI/ML for Networking` = ML/AI techniques *applied to* a networking problem (traffic prediction, congestion control with RL, etc.).

---

## Notes for Future Rules

<!-- Add new rules here as you iterate over the data.
- Consider: active network papers pre-2002 that look like packet processing
- Consider: Load Balancing — merge into Datacenter Networking or keep separate?
- Consider: Satellite Networks temporal constraint — most satellite networking papers are post-2015 (LEO constellations). Earlier papers about satellite protocols may need a different treatment.
-->
