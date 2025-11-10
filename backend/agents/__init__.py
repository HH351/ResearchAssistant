"""
Agent 管理模块

此模块负责管理和注册所有可用的 Agent
"""

from typing import Dict, Type, Any

# 在这里导入并注册你的 Agent
# 示例:
# from .my_agent import MyAgent

# Agent 注册表
AVAILABLE_AGENTS: Dict[str, Type[Any]] = {
    # "my_agent": MyAgent,
}


def get_agent(agent_name: str, config: Dict[str, Any] = None):
    """
    获取指定名称的 Agent 实例
    
    Args:
        agent_name: Agent 名称
        config: Agent 配置
        
    Returns:
        Agent 实例
        
    Raises:
        ValueError: 如果 Agent 不存在
    """
    if agent_name not in AVAILABLE_AGENTS:
        available = ", ".join(AVAILABLE_AGENTS.keys()) if AVAILABLE_AGENTS else "无"
        raise ValueError(
            f"Agent '{agent_name}' 不存在。可用的 Agent: {available}"
        )
    
    AgentClass = AVAILABLE_AGENTS[agent_name]
    return AgentClass(config=config)


def list_agents() -> Dict[str, Dict[str, Any]]:
    """
    列出所有可用的 Agent 及其信息
    
    Returns:
        Dict: Agent 名称到信息的映射
    """
    agents_info = {}
    for name, AgentClass in AVAILABLE_AGENTS.items():
        try:
            # 创建临时实例获取信息
            agent = AgentClass()
            agents_info[name] = agent.get_info()
        except Exception as e:
            agents_info[name] = {
                "name": name,
                "error": f"无法获取信息: {str(e)}"
            }
    
    return agents_info


__all__ = ['AVAILABLE_AGENTS', 'get_agent', 'list_agents']
