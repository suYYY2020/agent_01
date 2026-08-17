# 加载yml中的数据，供智能体读取
import yaml
from pathlib import Path

# 将yaml加载成字典
def load_yaml(file_path: str) -> dict:
    with open(file_path, 'r', encoding='utf-8') as f:
        # safe_load：只会加载，不会触发
        # load：加载过程中可以会执行其中的内置函数，存在安全风险
        return yaml.safe_load(f)


#  尝试读取主智能体和子智能体的配置文件与数据（供后续使用.）
#  项目的根地址
#project_root_path = Path(__file__).parent.parent
project_root_path = Path(__file__).parents[1]
yaml_file_path = project_root_path / 'prompt' / 'prompts.yml'

prompt_yaml_content = load_yaml(yaml_file_path)
print(prompt_yaml_content)

main_agent_content = prompt_yaml_content['main_agent']
print(main_agent_content)
sub_agents_content = prompt_yaml_content['sub_agents']
print(sub_agents_content)


