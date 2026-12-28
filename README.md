# Ignacio Bisi

**Software Engineer — Distributed Systems & AI Infrastructure**

## Intelligence is probabilistic. Reliability is engineered.

I build Python backends and data pipelines on AWS. I’m interested in how distributed systems handle AI workloads when machines differ in speed and availability.

## Engineering Philosophy

**How do we build reliable systems on top of probabilistic models?**

I approach AI infrastructure with the assumption that model outputs can be incomplete, inconsistent or incorrect.

I’m particularly interested in designing systems where validation, verification and observability are first-class architectural components.

My work explores how deterministic constraints, independent verification, continuous evaluation and explicit failure handling can make probabilistic systems more dependable.

- Assume failure.
- Validate every boundary.
- Verify independently.
- Measure uncertainty.
- Make failures observable.

## Research Interests

- **Inference:** distributed inference, heterogeneous computing, privacy-aware model routing, and cost and quality trade-offs
- **Reliability:** model evaluation, deterministic validation of outputs, evidence-based verification, and failure detection and recovery

## Architecture and Current Experiments

![Conceptual architecture: a request passes input validation and a model router to CUDA or Metal, then output validation and independent verification before the response. Failed checks lead to a retry, an alternative model, or abstention or human review.](assets/routing.svg)

This is a research concept, not a finished system. When a check fails, the system can retry, try another model, abstain or ask a person to review the result. Checks can miss errors too, so passing them is evidence, not proof.

### Routing inference across two machines

**When is it faster to wait for a busy worker than to send a request to an idle machine?**

I’m exploring this with CUDA and Metal. My first experiment compares two routing rules under the same workload. One picks the first available worker. The other estimates queue time plus inference time.

I’ll compare median and p95 latency, throughput and failed requests while keeping the model, quantization and prompts fixed.

## AWS Certification Journey

<!-- progress:study:start -->
**AWS Certified Machine Learning Engineer – Associate (MLA-C02)**

**Study progress · 0%**  
Not started yet

| Study area | Exam weight | Completed |
| --- | ---: | ---: |
| Data preparation for ML and AI | 28% | 0% |
| ML and foundation model development | 24% | 0% |
| Deployment and orchestration | 24% | 0% |
| Operations, monitoring and security | 24% | 0% |

<!-- progress:study:end -->

I track the share of planned study tasks completed in each area and weight it by the [AWS exam guide](https://docs.aws.amazon.com/aws-certification/latest/machine-learning-engineer-associate-02/mla-02-comparison.html). It shows how much of the plan I’ve finished, not whether I’m ready for the exam.

## Technology Stack

**Backend** · Python, Django, FastAPI, PostgreSQL, Redis  
**Infrastructure** · AWS, Terraform, Docker

## Beyond Engineering

Based in Tenerife. Away from the keyboard, I read and freedive.

[LinkedIn](https://www.linkedin.com/in/ignacio-bisi/)
