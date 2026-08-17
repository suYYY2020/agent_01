import os.path

from ragflow_sdk import RAGFlow
from ragflow.rag_config import _load_ragflow_env

# 创建RAGFlow客户端
api_key,base_url = _load_ragflow_env()
ragflow_client = RAGFlow(api_key = api_key, base_url = base_url)

# 代码创建知识库
def create_knowledge_base(knowledge_base_name, description):
    """
    必填：
    :param knowledge_base_name: 知识库 的名字
    :param description: 描述
    :return:
    """
    ds=ragflow_client.create_dataset(name=knowledge_base_name, description=description)
    print(f"知识库创建成功，知识库{ds}的ID为：{ds.id}")

if __name__ == '__main__':
    create_knowledge_base("代码创建的知识库", "今晚有大老鼠")

#  使用代码查询、上传文件到知识库
def upload_file_to_knowledge_base(kb_id,file_paths):
    """
    向知识库创建文件
    :param kb_id: 知识库ID
    :param file_paths: 文件路径列表
    :return:
    """
    # 1.连接ragflow客户端
    # 2.获取传入文件的知识库对象
    datasets = ragflow_client.list_datasets(id=kb_id,page_size=10,page=1)
    dataset = datasets[0]
    # 3.文件包装成对应的上传dict格式
    document_list = []
    for file_path in file_paths:
        file_name = os.path.basename(file_path)#获取文件名
        with open(file_path,'rb') as f:
            document_list.append({"display_name": file_name,"name": file_name, "blob": f.read()})

    # 4.进行文件上传
    dataset.upload_documents(document_list)

