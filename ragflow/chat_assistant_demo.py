# 对chat聊天助手和对应的会话处理！
import os.path

from ragflow_sdk import RAGFlow
from ragflow.rag_config import _load_ragflow_env

# 创建RAGFlow客户端
api_key, base_url = _load_ragflow_env()
ragflow_client = RAGFlow(api_key = api_key, base_url = base_url)


# 1.查询现在知识库中有哪些聊天助手与对应的知识库信息（方便知道rag可以为我们提供哪些帮助）
def get_assistant_list():
    #1.创建ragflow客户端
    #2.客户端查询所有的聊天助手
    chat_list = ragflow_client.list_chats()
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

    #4.拼接助手和知识库信息，返回供模型参考（lm知道你哪个助手干什么事情，可以调用对应的助手）
    return count_chat_info

if __name__ == '__main__':
    print(get_assistant_list())


# 2. 对某个助手进行提问
def ask_question(chat_name, question):
    """
    向某个助手发起提问（创建对话-》提问—》删除对话）
                                  --》dataset
    我们agent --》session --》chat --》dataset
                                  --》dataset
    :param chat_name: 助手名字，上一个工具get_assistant_list提供的助手名字
    :param question: 本次提问问题
    :return: 返回结果
    """
    # 1.创建ragflow客户端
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

if __name__ == '__main__':
    print(ask_question("法律援助助手", "骂人犯法吗"))
