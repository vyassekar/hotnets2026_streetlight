# Topic Classification Rules

Rules in this file are loaded by `topic_agent.py` at runtime.
Add, remove, or edit rules here — re-run `topic_agent.py` to apply.

---

## Valid Topics

These are the only topics the agent may assign (plus Miscellaneous):

- Active Networks
- Optical Networks
- Measurement & Troubleshooting
- Routing & Traffic Engineering
- Software-Defined Networking
- Video Streaming
- RDMA
- TCP and Congestion Control
- Wireless & Interference
- Programmable Switches
- Wide-Area Networks
- BGP and Inter-domain Routing
- CDN & Web
- IP Lookup, Packet Classification, and Packet Processing
- Sketches
- Security & Privacy
- P2P & Overlay
- Network Virtualization
- Mobile and Cellular
- AI/ML for Networking
- Networking for AI/ML
- Multicast
- Datacenter Networking
- Miscellaneous

---

## Exclusions

- **Exclude poster papers**: any paper whose title contains the word "poster" (case-insensitive) should be excluded entirely. Do not assign it any topic — return topic `EXCLUDE`.

---

## Temporal Constraints

Rules of the form: topic X cannot be assigned to papers published before year Y.
Violations are re-classified by the agent.

- `Software-Defined Networking`: not before **2008**
  - Reason: OpenFlow/SDN as a concept did not exist before the Casado et al. Ethane paper (SIGCOMM 2007) and McKeown et al. OpenFlow paper (CCR 2008). Papers before 2008 labelled SDN are almost certainly misclassified.

- `Programmable Switches`: not before **2014**
  - Reason: P4 (Bosshart et al.) was introduced at SIGCOMM 2014. Earlier "programmable" papers refer to active networks or software routers, not P4-style data-plane programmability.

---

## Keyword-Based Inference Rules

These rules override NMF suggestions. Apply them strictly before falling back to general reasoning.

### Software-Defined Networking
- If the title contains **OpenFlow** → `Software-Defined Networking`

### Programmable Switches
- If the title contains **P4**, **RMT**, or **switch code generation** → `Programmable Switches`

### Security & Privacy
- If the title contains **persona**, **deanonymiz**, **anonymiz**, **privacy**, **de-anonymiz** → `Security & Privacy`
  - Reason: these are privacy/security papers; NMF sometimes misclassifies them as SDN due to shared vocabulary.

### Wireless & Interference
- If the title contains **software radio** or **software-defined radio** → `Wireless & Interference`
  - Reason: software radio is a wireless technology, not SDN.

### IP Lookup, Packet Classification, and Packet Processing
- If the title contains **software router** → `IP Lookup, Packet Classification, and Packet Processing`
  - Reason: software routers are about packet processing, not SDN.

### Sketches
- If the title contains **sketch**, **SketchVisor**, **NitroSketch**, or **data plane measurement sketch** → `Sketches`
  - Reason: sketching algorithms for network measurement are their own research area.

### Measurement & Troubleshooting
- If the title contains **root cause**, **troubleshoot**, **fault localization**, **diagnosis**, or **anomaly detection** → `Measurement & Troubleshooting`
  - Reason: root cause analysis and fault diagnosis belong in measurement/troubleshooting, not SDN or general networking.

### Datacenter Networking
- If the title contains **datacenter topology**, **data center topology**, **datacenter fabric**, **data center fabric**, **fat tree**, **jellyfish**, **optical circuit switch**, **free space optic**, **reconfigurable datacenter**, or **firefly** → `Datacenter Networking`
  - Reason: datacenter topology, fabric design, and intra-datacenter optical/wireless links all belong under Datacenter Networking regardless of transport protocol.
- `Datacenter Networking` covers all research set *inside* a datacenter: topology, transport, fabric, scheduling, RDMA at datacenter scale, optical switching, and wireless datacenter links.
- The old label `Datacenter Transport` is now `Datacenter Networking` — treat them as the same topic.

### Network Virtualization
- **Virtual Private Networks (VPN) do not belong here.** VPN papers should go to `Security & Privacy` (if the focus is on privacy/encryption) or `Wide-Area Networks` (if the focus is on connectivity/overlay across WANs).
- `Network Virtualization` is reserved for papers about virtualizing network infrastructure itself: NFV, network slicing, virtual switches (e.g. OVS), hypervisor networking, and VM/container networking.

### Networking for AI/ML
- If the title contains **CXL**, **NVLink**, **GPU network**, **collective communication**, **AllReduce**, **model parallel**, or **LLM serving** → `Networking for AI/ML`
  - Reason: CXL and similar interconnects are primarily driven by AI/ML workloads.

### AI/ML for Networking
- If the title contains **deep learning**, **reinforcement learning**, **neural network**, **machine learning** combined with a networking context → `AI/ML for Networking`

---

## Semantic Rules

- `Miscellaneous` is always a valid assignment. Use it when a paper does not cleanly fit any topic above — do not force a poor fit.

- Do not split the same concept across two topics just because the NMF suggested one of them. Use whichever topic is the best single fit.

- `Networking for AI/ML` = the network is being designed/optimized *to serve* AI/ML workloads (e.g. training clusters, inference serving, GPU interconnects).
- `AI/ML for Networking` = ML/AI techniques are being *applied to* solve a networking problem (e.g. traffic prediction, congestion control with RL).

---

## Notes for Future Rules

<!-- Add new rules here as you iterate over the data.
- Consider: active network papers pre-2002 that look like packet processing
- Consider: RDMA temporal constraint (not before ~2010 for datacenter RDMA)
-->
