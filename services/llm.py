import json
# import ollama
from services.prompts import INITIAL_PROMT, EXPLAIN_PROMT, UPDATE_PROMPT
from bot.entities import GoalProfile
from services.rag import rag_explain
import openai
from bot.config import config
from json_repair import repair_json

class LLM:
    # def __init__(self):
    #     self.client = ollama.Client()
    def __init__(self):
        self.client = openai.OpenAI(
            api_key=config["LLM_token"],
            base_url="https://openrouter.ai/api/v1"
        )
    
    def parse_profile(self, user_request):
        prompt = INITIAL_PROMT.replace("{user_request}", user_request)
        print(f" USER: {user_request}")
        print(f" PROMPT: {prompt}")
        response = self.client.chat.completions.create( 
            model="tngtech/deepseek-r1t-chimera:free",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000
        )
        profile_dict = self._extract_json(response.choices[0].message.content)
        print(f"profile_dict: {profile_dict}") 
        profile = GoalProfile(**profile_dict)
        return profile
    
        # response = self.client.generate(model='qwen2:7b', prompt=prompt)
        # profile_dict = self._extract_json(response['response'])
        # profile = GoalProfile(**profile_dict)
        # return profile
    def update_profile(self, profile, current_request):

        if isinstance(profile, dict):
            current_profile_json = json.dumps(profile, indent=2, ensure_ascii=False)
        else:
            current_profile_json = profile.model_dump_json(indent=2)
        
        prompt = UPDATE_PROMPT.format(
            current_profile=current_profile_json,
            current_request=current_request
        )
        
        response = self.client.chat.completions.create(
            model="tngtech/deepseek-r1t-chimera:free",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        update_dict = self._extract_json(response.choices[0].message.content)
        
        allowed = {'goal', 'target_amount', 'term_years', 'risk_level', 
                'initial_amount', 'monthly_contribution', 'views'}
        valid_updates = {k: v for k, v in update_dict.items() if k in allowed}
        
        if isinstance(profile, dict):
            profile = GoalProfile.model_validate(profile)
        
        return profile.model_copy(update=valid_updates)

    # def update_profile(self, profile, current_request):

    #     if isinstance(profile, dict):
    #         profile = GoalProfile.model_validate(profile)

    #     prompt = UPDATE_PROMPT.format(
    #         current_profile=profile.model_dump_json(indent=2),
    #         current_request=current_request
    #     )
    #     response = self.client.chat.completions.create(
    #         model="tngtech/deepseek-r1t-chimera:free",
    #         messages=[{"role": "user", "content": prompt}],
    #         temperature=0.3
    #     )
    #     update_dict = self._extract_json(response.choices[0].message.content)

    #     allowed = {'goal', 'target_amount', 'term_years', 'risk_level', 
    #           'initial_amount', 'monthly_contribution', 'views'}
    #     valid_updates = {k: v for k, v in update_dict.items() if k in allowed}

    #     return profile.model_copy(update=valid_updates)
    
        # response = self.client.generate(model='qwen2:7b', prompt=prompt)
        # update_dict = self._extract_json(response['response'])
        # updated_profile = profile.model_copy(update=update_dict)
        # return updated_profile 
    
    def explain_portfolio(self, profile, portfolio):
        context_text = rag_explain()
        profile_text = profile.model_dump_json(indent=2)
        portfolio_text = json.dumps(portfolio, indent=2, ensure_ascii=False)
        prompt = EXPLAIN_PROMT.format(profile=profile_text, context_text=context_text, portfolio=portfolio_text) 
        response = self.client.chat.completions.create(
            model="tngtech/deepseek-r1t-chimera:free",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3, 
            max_tokens=2000
        )
        return response.choices[0].message.content
    
        # response = self.client.generate(model='qwen2:7b', prompt=prompt)
        # return response['response']

    def _extract_json(self, text):
        try:
            return json.loads(repair_json(text or "{}"))
        except:
            return {}
        # start = text.find('{')
        # end = text.rfind('}') + 1
        # if start != -1 and end != 0:
        #     try:
        #         return json.loads(text[start:end])
        #     except:
        #         pass
        # return {}
