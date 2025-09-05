from typing import List, Dict, Any

from agents import HouseOwnerAgent, CompanyAgent
from communication import NegotiationMessage

from openai import OpenAI
import json

from .shared_data import global_list

from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")

class MyACMEAgent(HouseOwnerAgent):

    def __init__(self, role: str, budget_list: List[Dict[str, Any]]):
        super(MyACMEAgent, self).__init__(role, budget_list)
        self.client = OpenAI(api_key=api_key)
        self.seed = 42

        #Auction dicts
        self.crt_auction_prices = {}
        self.accepting_companies = {}

        #Negotiation dicts
        self.negotiation_prices = {}
        self.agent_responses = {}  # Track how agents respond in negotiations

        self.winners = {}


    def _get_llm_response(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        response = self.client.chat.completions.create(
            model="gpt-4.1-mini",
            messages = [
                {'role': "system", "content": system_prompt},
                {'role': "user", "content": user_prompt}
            ],
            temperature=0,
            seed=self.seed,
            response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)

    def propose_item_budget(self, auction_item: str, auction_round: int) -> float:
        system_prompt = f"""
            You are an ACME agent that is doing a Reverse Dutch Auction for choosing a company to conduct services in the field of {auction_item}.
            There are a total of 3 auction rounds.
            The budget for this particular item is {self.budget_dict[auction_item]};
            The strategy you must follow is this: in the first round, start at 30% of the total budget. In the next rounds, add another 30% of the total budget. Example: in round 1, the offer is equal to 30% of the budget; in the round 2, the offer is equal to 30+30=60% of the budget, and so on.
            The goal is to secure a contract below the budget.
        """

        if auction_item in self.accepting_companies.keys():
            num_accepted = len(self.accepting_companies[auction_item][0])
            acc_companies = self.accepting_companies[auction_item][0]
        else:
            num_accepted = 0
            acc_companies = None

        

        user_prompt = f"""
            The current status of the auction:
            Current round: {auction_round+1} out of 3;
            Previous offer: {0.3 * auction_round * self.budget_dict[auction_item] if auction_round > 0 else None};
            The maximum budget: {self.budget_dict[auction_item]};
            These companies have accepted so far: {acc_companies}; {num_accepted} contracts;
            What should the next offer be?
            Think about it step by step, analyzing advantages and risks of its current situation.

            Return JSON with keys: reasoning, offer_price.
        """

        response = self._get_llm_response(system_prompt, user_prompt)

        self.crt_auction_prices[auction_item] = float(response['offer_price'])

        # print("OFFER: ", float(response['offer_price']))

        global_list.append((f"ACME_auc_propose_{auction_item}_r{auction_round}", response['reasoning']))

        return float(response['offer_price'])

    def notify_auction_round_result(self, auction_item: str, auction_round: int, responding_agents: List[str]):
        if responding_agents:
            print(f"{responding_agents} have accepted the proposal for {auction_item} in round {auction_round}")
            self.accepting_companies[auction_item] = (responding_agents, self.crt_auction_prices[auction_item])


            #Update the negotiation_prices history (store the participants for a specific specialty)
            if auction_item not in self.negotiation_prices:
                self.negotiation_prices[auction_item] = {}
            for agent in responding_agents:
                self.negotiation_prices[auction_item][agent] = None

        else:
            print(f"No accept for {auction_item} in round {auction_round}")
        
        

    def provide_negotiation_offer(self, negotiation_item: str, partner_agent: str, negotiation_round: int) -> float:
        init_auction_price = self.accepting_companies[negotiation_item][1]

        previous_offer = self.negotiation_prices[negotiation_item][partner_agent]

        system_prompt = f"""
            You are an ACME agent that is engaged in a Monotonic Concession Negotiation for choosing a company to conduct services for the specialty: {negotiation_item}.

            You are negotiating with the contractor agent {partner_agent}.
            In total, there are {len(self.accepting_companies[negotiation_item][0])} contractor companies that want this contract.
            There are a total of 3 negotiation rounds.
            The initial price decided in the auction stage is {init_auction_price}.
            The strategy you must follow is based on a multiplication factor that you will update each round and, for every round, the offered price will be the multiplication of this factor with the price decided in the auction stage.
            This is how the multiplication factor must be updated: start at 0.7 (70% of the decided auction price).
            The more competitors there are for a specific contract, the more you can lift the proposed offer. For every competitor, increase the factor with 0.03 (for one competitor, the factor must be equal to 0.7+0.03=0.73, and so on).
            For every new round, increase the factor with an additional 0.05 (for round 1, add 0.05; for round 2, add 0.05+0.05, and so on).
            However, you must not exceed the price that the partner agent offers in the previous round. The upper limit you can go up to is this price proposed by the contractor agent.
            Also, you must not exceed your maximum available budget for the specialty.
            The goal is to secure a contract below the budget.
        """

        user_prompt = f"""
            The current status of the negotiation:
            Negotiation specialty: {negotiation_item}
            Current round: {negotiation_round+1} out of 3;
            Previous counter-offer was {previous_offer}.
            Number of competitors: {len(self.accepting_companies[negotiation_item][0])}.

            The maximum budget is {self.budget_dict[negotiation_item]}.
            What should the next offer be?
            
            Think about it step by step, analyzing advantages and risks of its current situation.
            
            Return JSON with keys: reasoning, negotiation_price.
        """
        response = self._get_llm_response(system_prompt, user_prompt)

        self.negotiation_prices[negotiation_item][partner_agent] = float(response['negotiation_price'])

        global_list.append((f"ACME_negot_offer_{negotiation_item}_r{negotiation_round}_part_{partner_agent}", response['reasoning']))

        return float(response['negotiation_price'])
        
    def notify_partner_response(self, response_msg: NegotiationMessage) -> None:
        partner = response_msg.sender
        item = response_msg.negotiation_item
        offer = response_msg.offer

        self.negotiation_prices[item][partner] = offer

    def notify_negotiation_winner(self, negotiation_item: str, winning_agent: str, winning_offer: float) -> None:
        print(f"Winner for {negotiation_item}: {winning_agent} with offer {winning_offer}")

        self.winners[negotiation_item] = (winning_agent, winning_offer)



class MyCompanyAgent(CompanyAgent):

    def __init__(self, role: str, specialties: List[Dict[str, Any]]):
        super(MyCompanyAgent, self).__init__(role, specialties)
        self.client = OpenAI(api_key=api_key)
        self.seed = 42

        # Auction dicts
        self.auction_prices = {}  # Store auction prices  accepted
        self.won_bids = {}

        # Negotiation dicts
        self.won_contracts = {}
        self.negotiation_prices = {}

        self.profit_margin = 0.2  # Target 20% profit margin

    def _get_llm_response(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        response = self.client.chat.completions.create(
            model="gpt-4.1-mini",
            messages = [
                {'role': "system", "content": system_prompt},
                {'role': "user", "content": user_prompt}
            ],
            temperature=0,
            seed=self.seed,
            response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)

    def decide_bid(self, auction_item: str, auction_round: int, item_budget: float) -> bool:
        system_prompt = f"""
            You are a Contractor Company agent that is participating in a Reverse Dutch Auction trying to sign a contract for providing services for the specialty {auction_item}.

            There are a total of 3 auction rounds.
            Your minimum accepted price for this specialty is {self.specialties[auction_item]}

            You should accept the ACME Agent's offer only if they offer you at least the minimum accepted price.
            If they don't offer a high enough price, decline the bid.
            
            So far, you won {len(self.won_bids)} bids.
            Your goal is to secure at least one contract/bid for one of the specialties.
        """

        user_prompt = f"""
            The current status of the auction:
            Current round: {auction_round + 1} out of 3;
            Current offer: {item_budget};
            
            Should we accept?
            Think about it step by step, analyzing advantages and risks of its current situation.

            Return JSON with keys: reasoning, should_bid.

            The should_bid key must have one of the following values: 'yes' or 'no'.
        """

        response = self._get_llm_response(system_prompt, user_prompt)

        print("Response: ",response['should_bid'])

        global_list.append((f"Contractor_{self.name}_auc_bid_{auction_item}_r{auction_round}", response['reasoning']))

        if response['should_bid']=='yes':
            self.auction_prices[auction_item] = item_budget

        return response['should_bid']=='yes'


    def notify_won_auction(self, auction_item: str, auction_round: int, num_selected: int):
        print(f"Agent {self.name} won auction for {auction_item} in round {auction_round} (total winners: {num_selected})")

        self.won_bids[auction_item] = {
            'num_participants': num_selected,
            'price': self.auction_prices[auction_item],
        }

        #Update the negotiation_prices history (store the participants for a specific specialty)
        if auction_item not in self.negotiation_prices:
            self.negotiation_prices[auction_item] = {}

        self.negotiation_prices[auction_item] = {
            'acme_last_offer': None,
            'our_last_offer': None
        }




    def respond_to_offer(self, initiator_msg: NegotiationMessage) -> float:
        item = initiator_msg.negotiation_item
        round_num = initiator_msg.round
        received_offer = initiator_msg.offer
        
        # Get our previous offer to ensure monotonic concession
        if item not in self.negotiation_prices:
            self.negotiation_prices[item] = {
            'acme_last_offer': None,
            'our_last_offer': None
        }
        our_previous_offer = self.negotiation_prices[item]['our_last_offer']

        system_prompt = f"""
            You are a Contractor Company agent that is participating in a Monotonic Concession Negotiation trying to sign a contract for the specialty {item}.
            There are a total of 3 negotiation rounds.
            Your base cost for this specialty is {self.specialties[item]}.
            You initially aim for a profit of {self.profit_margin * 100}% compared to your initial threshold. The ideal offer price is {self.specialties[item] * (1 + self.profit_margin)}.  
            However, you have to adjust your expectations based on the current round number, the number of competitors and the number of already signed contracts.
            For each competitor, reduce the ideal offer price by 5% of your base cost.
            For each round after the first, reduce further by 5% of your base cost.
            If you signed 0 contracts so far, and you only have 1 negotiation in progress, reduce further by 10% of your base cost.
            Be careful to cumulate all the reductions, based on the round number.
            
            If ACME offer is below your current acceptable price, respond with a counter-offer calculated as follows:
            Compute the shortfall:
            shortfall = (acceptable_price - received_offer) / acceptable_price
            Adjust for competition:
            counter_factor = 1 + (shortfall * (1 + 0.1 * number_of_competitors))
            Generate the counter-offer:
            counter_offer = received_offer * counter_factor
            Cap the counter-offer at 95% of your previous offer to maintain a monotonic concession.

            The goal is to secure a contract in at least one of the fields.
        """

        user_prompt = f"""
            The current status of the auction:
            Current round: {round_num + 1} out of 3;
            Remaining negotiation items: {len(self.negotiation_prices)} (including the current one);
            Number of competitors: {self.won_bids[item]['num_participants']};
            Your last counter-offer: {our_previous_offer};
            Signed contracts so far: {len(self.won_contracts)}

            Current offer by the ACME agent: {received_offer};
            
            
            Should we accept?
            If you accept, then counter offer with the same price that you were offered by the ACME.
            Think about it step by step, analyzing advantages and risks of its current situation.

            Return JSON with keys: reasoning, counter_offer.

        """
        response = self._get_llm_response(system_prompt, user_prompt)

        

        if item not in self.negotiation_prices:
            self.negotiation_prices[item] = {
            'acme_last_offer': None,
            'our_last_offer': response['counter_offer']
        }
        else:
            self.negotiation_prices[item]["our_previous_offer"] = response['counter_offer']

        global_list.append((f"Contractor_{self.name}_negot_off_{item}_r{round_num}", response['reasoning'], response['counter_offer']))

        return response['counter_offer']



    def notify_contract_assigned(self, construction_item: str, price: float) -> None:
        profit = price - self.specialties[construction_item]
        profit_percentage = (profit / self.specialties[construction_item]) * 100
        print(f"Agent {self.name} awarded contract for {construction_item} at {price}")
        print(f"Cost: {self.specialties[construction_item]}, Profit: {profit} ({profit_percentage:.2f}%)")

        self.won_contracts[construction_item] = {
            'accepted_price': price,
            'profit': profit
        }
    

    def notify_negotiation_lost(self, construction_item: str) -> None:
        print(f"Agent {self.name} lost negotiation for {construction_item}")

        self.negotiation_prices.pop(construction_item)


