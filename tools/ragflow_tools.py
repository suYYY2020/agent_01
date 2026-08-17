from langchain_core.tools import tool
#  get_assistant_list() 获取聊天助手与知识库信息
#  creat_ask_delete() 创建会话，提问，删除会话

from ragflow_sdk import RAGFlow

from api.monitor import monitor
from ragflow.rag_config import _load_ragflow_env

# 创建RAGFlow客户端
api_key, base_url = _load_ragflow_env()
ragflow_client = RAGFlow(api_key = api_key, base_url = base_url)


# 1.查询现在知识库中有哪些聊天助手与对应的知识库信息（方便知道rag可以为我们提供哪些帮助）
@tool
def get_assistant_list() ->str:
    """
        【工具功能】获取 RAGFlow 中所有聊天助手信息
        适用场景：Agent 需要确认当前有哪些可用助手，及每个助手绑定的知识库范围时调用
        返回：结构化字符串（助手名称+功能介绍+关联知识库）
    """
    # 埋点：告诉前端
    monitor.report_tool(tool_name="ragflow聊天助手列表查询工具")

    #1.创建ragflow客户端
    try:
        #2.客户端查询所有的聊天助手
        chat_list = ragflow_client.list_chats()
        if not chat_list:
            return "没有聊天助手"
        #3.查询聊天助手的知识库信息
        count_chat_info = "" # 存储所有的会话信息
        for chat in chat_list:
            dataset_names = []
            dataset_list = chat.dataset_ids  #当前聊天助手关联的知识库
            if dataset_list and isinstance(dataset_list, list):
                # 知识库的name
                for dataset in dataset_list:
                    print(f"Chat: {chat.name}, Dataset: {dataset}")
                    dataset_names.append(dataset["name"]) #将一个助手的所有知识库的名字加入列表中
            # 拼接当前知识库助手的信息+知识库信息
            count_chat_info += f"助手名称: {chat.name}, 功能描述: {chat.description}, 关联的知识库: {', '.join(dataset_names)} \n"
        # 4.拼接助手和知识库信息，返回供模型参考（lm知道你哪个助手干什么事情，可以调用对应的助手）
        return count_chat_info
    except Exception as e:
        return f"获取知识库助手列表失败：{str(e)}"





# 2. 对某个助手进行提问
@tool
def creat_ask_delete(chat_name, question)->str:
    """
    向某个助手发起提问（创建对话-》提问—》删除对话）
                                  --》dataset
    我们agent --》session --》chat --》dataset
                                  --》dataset
    :param chat_name: 助手名字，上一个工具get_assistant_list提供的助手名字
    :param question: 本次提问问题
    :return: 返回结果
    """
    monitor.report_tool(tool_name="ragflow聊天助手提问工具", args={"chat_name": chat_name, "question": question})
    # 1.创建ragflow客户端
    try:
        # 2.查询对应name的chat
        chats = ragflow_client.list_chats(name=chat_name)
        use_chat = chats[0]
        # 3.chat上创建会话
        session = use_chat.create_session(name="temp_session_ask")
        # 4.使用会话进行提问
        response = session.ask(question, stream=True) #流式输出
        result="" # 存储结果
        for part in response:
            # 数据存在对象的content属性中，流式输出
            result += part.content
        # 5.关闭提问的会话,用chat关闭会话
        use_chat.delete_sessions(ids=[session.id])
        # 6.返回结果
        return result
    except Exception as e:
        return f"获取知识库助手列表失败，错误信息为：{str(e)}"



