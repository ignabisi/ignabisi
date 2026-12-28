# Ignacio Bisi

**Software Engineer — Distributed Systems & AI Infrastructure**

## Intelligence is probabilistic. Reliability is engineered.

I build backend systems, data pipelines and cloud infrastructure. My current focus is on distributed inference and the engineering challenges of building reliable systems around probabilistic models.

## Engineering Philosophy

**How do we build reliable systems on top of probabilistic models?**

I approach AI infrastructure with the assumption that every model output can be wrong. Validation, independent verification and observability are fundamental to how I design systems.

- Assume failure.
- Validate every boundary.
- Verify independently.
- Measure uncertainty.
- Make failures observable.

## Architecture

![Conceptual architecture: a request passes input validation and a model router to a CUDA or Metal worker, then output validation and independent verification before the response. Failed checks lead to a retry, an alternative model, or abstention or human review.](assets/routing.svg)

This is a research concept, not a finished system. The router chooses an inference worker by weighing capacity, cost, quality and privacy. When a check fails, the system can retry, try another model, abstain or ask a person to review the result. Checks can miss errors too, so passing them is evidence, not proof.

## Research & Experiments

Both experiments are planned, so there are no results yet.

### Routing inference across two machines

**When is it faster to wait for a busy worker than to send a request to an idle machine?**

I’m exploring this with CUDA and Metal. My first experiment compares two routing rules under the same workload. One picks the first available worker. The other estimates queue time plus inference time.

I’ll compare median and p95 latency, throughput and failed requests while keeping the model, quantization and prompts fixed.

### Validation of probabilistic outputs

**How much reliability can deterministic validation add to probabilistic inference?**

I’m designing an experiment to evaluate how different validation strategies affect the reliability of structured model outputs.

The experiment will compare:

- Unvalidated model outputs.
- Schema-based validation.
- Deterministic business rules.
- Independent verification.
- Validation with bounded retries and abstention.

I’ll measure task accuracy, false acceptance rates, false rejection rates, latency and cost per verified successful task against a predefined ground truth.

The goal is to understand where validation improves reliability, where it fails and what it costs.

## AWS Certification Journey

<!-- progress:study:start -->
**AWS Certified Machine Learning Engineer – Associate (MLA-C02)**

**Study progress · 0%**  
Not started yet

![Study progress: 0%](assets/progress.svg)

| Study area | Exam weight | Completed |
| --- | ---: | ---: |
| Data preparation for ML and AI | 28% | 0% |
| ML and foundation model development | 24% | 0% |
| Deployment and orchestration | 24% | 0% |
| Operations, monitoring and security | 24% | 0% |

<!-- progress:study:end -->

I track the share of planned study tasks completed in each area and weight it by the [AWS exam guide](https://docs.aws.amazon.com/aws-certification/latest/machine-learning-engineer-associate-02/mla-02-comparison.html). It shows how much of the plan I’ve finished, not whether I’m ready for the exam.

[Explore my learning journey](https://github.com/ignabisi/aws-ml-engineer)

## Technology Stack

**Backend** · Python, Django, FastAPI, PostgreSQL, Redis  
**Infrastructure** · AWS, Terraform, Docker

## Beyond Engineering

Based in Tenerife. Away from the keyboard, I read and freedive.

[LinkedIn](https://www.linkedin.com/in/ignacio-bisi/)
