# Ignacio Bisi

**Software Engineer · Distributed Systems & AI Infrastructure**

I build Python backends and data pipelines on AWS. I’m interested in how distributed systems handle AI workloads when machines differ in speed and availability.

## Certification goal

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

I track the share of planned study tasks completed in each area and weight it by the [AWS exam guide](https://docs.aws.amazon.com/aws-certification/latest/machine-learning-engineer-associate-02/mla-02-comparison.html).

## Routing inference across two machines

![Proposed routing experiment with CUDA and Metal workers](assets/routing.svg)

**When is it faster to wait for a busy worker than to send a request to an idle machine?**

I’m exploring this with CUDA and Metal. My first experiment compares two routing rules under the same workload. One picks the first available worker. The other estimates queue time plus inference time.

I’ll compare median and p95 latency, throughput and failed requests while keeping the model, quantization and prompts fixed.

## Tools

**Backend** · Python, Django, FastAPI, PostgreSQL, Redis  
**Infrastructure** · AWS, Terraform, Docker

[LinkedIn](https://www.linkedin.com/in/ignacio-bisi/)

Based in Tenerife. Away from the keyboard, I read and freedive.
