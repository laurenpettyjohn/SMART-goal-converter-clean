from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain.schema import SystemMessage, HumanMessage

# Load environment variables
load_dotenv()

app = FastAPI(title="SMART Goal Converter Agent", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Initialize LLM
def _init_llm():
    if os.getenv("ANTHROPIC_API_KEY"):
        return ChatAnthropic(
            model="claude-3-5-sonnet-20241022",
            temperature=0.7,
            max_tokens=2000
        )
    else:
        raise ValueError("Please set ANTHROPIC_API_KEY in your .env file")

llm = _init_llm()

# Pydantic models
class GoalRequest(BaseModel):
    vague_goal: str
    goal_type: str = "personal"  # personal, professional, fitness, learning
    timeline: str = "3 months"  # 1 week, 1 month, 3 months, 6 months, 1 year

class SMARTGoal(BaseModel):
    specific: str
    measurable: str
    achievable: str
    relevant: str
    time_bound: str
    milestones: List[Dict[str, Any]]

class GoalResponse(BaseModel):
    original_goal: str
    smart_goal: SMARTGoal
    action_plan: List[str]
    success_metrics: List[str]

# Goal Analysis Agent
def goal_analysis_agent(vague_goal: str, goal_type: str) -> Dict[str, Any]:
    """Analyzes the vague goal and extracts key elements"""
    
    system_prompt = f"""You are a Goal Analysis Agent. Your job is to analyze vague goals and extract key elements.

Goal Type: {goal_type}
Vague Goal: {vague_goal}
Extract and return:
1. Core objective (what they really want to achieve)
2. Current state (where they are now)
3. Desired state (where they want to be)
4. Key challenges (what might prevent success)
5. Success indicators (how they'll know they succeeded)

Return your analysis in a structured format."""
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Analyze this goal: {vague_goal}")
    ]
    
    response = llm.invoke(messages)
    return {"analysis": response.content}

# SMART Criteria Agent
def smart_criteria_agent(goal_analysis: Dict[str, Any], timeline: str) -> SMARTGoal:
    """Converts goal analysis into SMART criteria"""
    
    system_prompt = f"""You are a SMART Criteria Agent. Convert the goal analysis into SMART criteria.

Timeline: {timeline}

Return your response in this EXACT format:
SPECIFIC: [specific goal description]
MEASURABLE: [measurable criteria]
ACHIEVABLE: [achievable description]
RELEVANT: [relevant description]
TIME-BOUND: [time-bound description]

MILESTONES:
1. [milestone name] - [date] - [description]
2. [milestone name] - [date] - [description]
3. [milestone name] - [date] - [description]"""
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Convert this analysis to SMART criteria: {goal_analysis['analysis']}")
    ]
    
    response = llm.invoke(messages)
    content = response.content
    
    # Parse the response
    lines = content.split('\n')
    specific = ""
    measurable = ""
    achievable = ""
    relevant = ""
    time_bound = timeline
    milestones = []
    
    for line in lines:
        if line.startswith('SPECIFIC:'):
            specific = line.replace('SPECIFIC:', '').strip()
        elif line.startswith('MEASURABLE:'):
            measurable = line.replace('MEASURABLE:', '').strip()
        elif line.startswith('ACHIEVABLE:'):
            achievable = line.replace('ACHIEVABLE:', '').strip()
        elif line.startswith('RELEVANT:'):
            relevant = line.replace('RELEVANT:', '').strip()
        elif line.startswith('TIME-BOUND:'):
            time_bound = line.replace('TIME-BOUND:', '').strip()
        elif line.strip().startswith(('1.', '2.', '3.', '4.', '5.')):
            # Parse milestone
            parts = line.split(' - ')
            if len(parts) >= 3:
                milestones.append({
                    "name": parts[0].strip(),
                    "date": parts[1].strip(),
                    "description": parts[2].strip()
                })
    
    return SMARTGoal(
        specific=specific or "Goal not specified",
        measurable=measurable or "Metrics not defined",
        achievable=achievable or "Achievability not assessed",
        relevant=relevant or "Relevance not established",
        time_bound=time_bound,
        milestones=milestones or [
            {"name": "Milestone 1", "date": "Week 1", "description": "First milestone"},
            {"name": "Milestone 2", "date": "Week 2", "description": "Second milestone"},
            {"name": "Milestone 3", "date": "Week 3", "description": "Third milestone"}
        ]
    )

# Main conversion endpoint
@app.post("/convert-goal", response_model=GoalResponse)
async def convert_goal(request: GoalRequest):
    """Convert a vague goal into a SMART goal with action plan"""
    
    try:
        # Step 1: Analyze the goal
        goal_analysis = goal_analysis_agent(request.vague_goal, request.goal_type)
        
        # Step 2: Convert to SMART criteria
        smart_goal = smart_criteria_agent(goal_analysis, request.timeline)
        
        # Step 3: Generate action plan
        action_plan = [
            "Define specific success metrics",
            "Set up tracking system",
            "Create milestone checkpoints",
            "Establish accountability measures"
        ]
        
        # Step 4: Define success metrics
        success_metrics = [
            "Complete all milestones on time",
            "Achieve measurable progress indicators",
            "Maintain consistent effort and focus"
        ]
        
        return GoalResponse(
            original_goal=request.vague_goal,
            smart_goal=smart_goal,
            action_plan=action_plan,
            success_metrics=success_metrics
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error converting goal: {str(e)}")

# Health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "smart-goal-converter"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
