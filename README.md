# MAS HW - LLM Agents in Auctions and Negotiations

A multi-agent simulation where a company uses AI-powered contractors to complete construction projects through a combination of reverse auctions and automated negotiations. The reasoning for each agent is powered by an LLM (GPT-4.1-mini, using the OpenAI API).

## Reasoning principle

This project models a real-world contracting scenario:
1. ACME Corp needs to hire for four construction tasks: structural design, building, electrical/plumbing, and interior design.
2. It uses a Reverse Dutch Auction for each task: starting with a low price and raising it until a contractor agrees to bid.
3. For all interested contractors, ACME enters a Monotonic Concession Protocol to negotiate the price down over several rounds.
4. The contract is awarded to the company with the best final offer.

## The Agents

  - ACMEAgent: Represents the buying company. Its goal is to complete the project under budget. It decides the starting price for auctions and how to negotiate with multiple contractors.
  - CompanyAgent(A-F): Represents specialized contractors. Their primary goal is to win contracts for reputation, and their secondary goal is to maximize profit. They decide if and when to bid, and how to respond to negotiation offers.

# Attribution
This project was developed as part of a Multi-Agent Systems assignment. The core simulation environment, communication protocols, and base agent classes were provided as support code. My contribution focused entirely on implementing the Autonomous Reasoning Engine within student_agent.py, including the prompt engineering, strategic decision logic, and LLM integration.

## Core contributions
  - LLM Reasoning Engine: developed the student_agent.py module, which serves as the brain for both the buyer (ACME) and the contractors.
  - Prompt Engineering: Designed multi-stage system and user prompts for GPT-4.1-mini to enforce game-theoretic strategies.
  - Autonomous Decision Logic:
      - Reverse Dutch Auction: Programmed ACME's logic to discover prices by incrementally raising bids.
      - Monotonic Concession Protocol: Engineered the reasoning for agents to concede price points over 3 rounds while maintaining profitability.
