import shutil
from pathlib import Path

from langchain_classic.chains.question_answering.map_reduce_prompt import messages
from langgraph.checkpoint.memory import InMemorySaver

from api.context import set_session_context, set_thread_context, reset_session_context
from agent.subagent.knowledge_base_agent import knowledge_base_agent
from agent.subagent.database_query_agent import database_query_agent
from agent.subagent.network_search_agent import network_search_agent

# main_agent tool导入
from tools.markdown_tools import generate_markdown
from tools.pdf_tools import convert_md_to_pdf
from tools.upload_file_read_tool import read_file_content

from deepagents import create_deep_agent

from agent.llm import model
from agent.prompts import main_agent_content

from api.monitor import monitor

main_agent = create_deep_agent(
    model=model,
    tools=[
        generate_markdown,
        convert_md_to_pdf,
        read_file_content,
    ],
    subagents=[
        knowledge_base_agent,
        database_query_agent,
        network_search_agent,
    ],
    system_prompt=main_agent_content["system_prompt"],
    checkpointer=InMemorySaver(),
)

# 执行
"""
   1.执行主智能体一定选用异步
   2.什么时候触发我们的主智能体执行
   3.客户端 -》 api/task -> fastapi -> 异步执行 -》main_agent的运行（异步）
   4.main_agent 执行stream流式处理 -》调用工具 -》已经埋好了点
                                   子智能体 -》结果解析 ——》name ——》task _> monitor ->发送子智能体
                                   调用最终结果  ——》结果 -》monitor -》发送结果的方法
                                   开启调用以后 -》当前会话 -》 文件夹地址——》推送前端
"""

project_root_path = Path(__file__).parents[1].resolve()

async def run_deep_agent(task_query, session_id):
    """
    定义流式+异步执行
    返回： 会话文件返回  调用子智能体  调用最终结果
    :return:
    """

    print(f"当前会话的main_agent开始执行，会话id：{session_id}")

    # 准备工作[1.session_dir(前端)，2.relative_session_dir(大模型)，3.上传文件拼接上传文件专属的提示词]
    session_dir = project_root_path / "output" / f"session_{session_id}"
    # 文件夹若没有，第一次创建，存在，不管
    session_dir.mkdir(parents=True, exist_ok=True)
    # \ \n \t -> /
    session_dir_str = str(session_dir).replace("\\", "/")
    # 获取相对文件夹
    relative_session_dir_str = str(session_dir.relative_to(project_root_path)).replace("\\", "/")
    # 处理上传文件
    update_dir_path = project_root_path / "upload" / f"session_{session_id}"
    updated_info_prompt = ""
    if update_dir_path.exists():
        files = [f.name for f in update_dir_path.iterdir() if f.is_file()]
        # 将上传文件统一赋值到output_dir 方便前端统一读取
        if files:
            for filename in files:
                # 将源文件复制到目标文件夹，copy2：拷贝文件时保留文件属性
                shutil.copy2(update_dir_path / filename, session_dir / filename)
            # 构建提示词
            updated_info_prompt = (f"\n    [已上传文件] 已加载到工作目录:\n" +
                             "\n".join([f"    - {f}" for f in files]) +
                             "\n    请优先使用工具(read_file_content)读取并参考这些文件。")
    # 1.当前会话的对应的session_id session_dir 存储到contextVars [后续工具获取，socket -》 推送消息] 2.调用monitor给前端推送session_dir信息
    session_dir_token=set_session_context(session_dir_str)
    session_id_token=set_thread_context(session_id)
    monitor.report_session_dir(session_dir_str)

    # 执行main_agent
    config = {
        "configurable":{
            "thread_id": session_id
        }
    }
    # 构建提示词
    path_instruction = f"""
        【工作环境指令】
        工作目录: {relative_session_dir_str}
        {updated_info_prompt}

        规则：
        1. 新生成文件必须保存到工作目录：'{relative_session_dir_str}/filename'
        2. 使用相对路径，禁止使用绝对路径
        3. 若存在上传文件，请先分析内容
        """

    # 反馈结果
    try:
        async for chunk in main_agent.astream({
            "messages":[
                {
                    "role": "user",
                    "content": task_query+path_instruction
                }
            ]
        }, config=config):
            for node_name,state in chunk.items():
                if not state or "messages" not in state:
                    continue
                messages=state["messages"]
                if messages and isinstance(messages, list):
                    last_msg = messages[-1]
                    if node_name == "model":
                        if last_msg.tool_calls:
                            # 工具和子智能体
                            for tool_call in last_msg.tool_calls:
                                if tool_call["name"]=="task":
                                    # 调用某个子智能体
                                    monitor.report_assistant(tool_call['args']['subagent_type'],{'description':tool_call['args']['description']})
                        elif last_msg.content:
                            # 最终结果
                            print(f"主智能体的最终结果：", {last_msg.content[:100]})
                            monitor.report_task_result(last_msg.content)

    except Exception as e:
        monitor._emit("error", f"执行主智能体发生错误信息: {e}")
    finally:
        # 释放资源
        reset_session_context(session_dir_token, session_id_token)

