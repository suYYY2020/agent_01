import os
from pydoc import describe

from dotenv import load_dotenv
from api.monitor import monitor
from mysql.connector import connect, Error
from typing import Annotated, List
from langchain_core.tools import tool

load_dotenv()


# 加载配置文件方便后续使用
def get_db_config():
    """Get database configuration from environment variables."""
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER"),
        "password": os.getenv("MYSQL_PASSWORD"),
        "database": os.getenv("MYSQL_DATABASE"),
        "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
        "collation": os.getenv("MYSQL_COLLATION", "utf8mb4_unicode_ci"),
        "autocommit": True,
        "sql_mode": os.getenv("MYSQL_SQL_MODE", "TRADITIONAL")
    }
    # 移除 None 值（核心必要操作）
    config = {k: v for k, v in config.items() if v is not None}

    # 补充：校验核心配置是否存在（可选但推荐）
    required_keys = ["user", "password", "database"]
    missing_keys = [k for k in required_keys if k not in config]
    if missing_keys:
        raise ValueError(f"缺失数据库核心配置：{', '.join(missing_keys)}")

    return config

# 定义查看数据库表的工具
"""
【mysql.connector 核心 API 说明（针对 connect/cursor）】
1. connect 函数：
   - 作用：建立与 MySQL 数据库的连接，返回一个 Connection 对象；
   - 使用方式：connect(**config)，config 为包含 host/user/password 等的字典；
   - 上下文管理器：推荐用 with 语句（with connect(**config) as conn），自动关闭连接，避免资源泄露；
   - 核心属性/方法：
     - conn.cursor(): 创建游标对象（执行 SQL 的核心）；
     - conn.commit(): 提交事务（autocommit=True 时无需手动调用）；
     - conn.close(): 关闭连接（with 语句自动执行）。
2. cursor 游标对象：
   - 作用：执行 SQL 语句、获取查询结果的核心对象；
   - 创建方式：conn.cursor()；
   - 上下文管理器：with conn.cursor() as cursor，自动关闭游标；
   - 核心方法：
     - cursor.execute(sql): 执行单条 SQL 语句（如 SHOW TABLES/SELECT/INSERT）；
     - cursor.executemany(sql, params): 批量执行 SQL 语句（如批量插入）；
     - cursor.close(): 关闭游标（with 语句自动执行）。
3. 【重点】cursor 执行 DQL/DML 后的结果解析：
   ▶ DQL（数据查询语言，如 SELECT/SHOW）：查询类操作，返回「数据结果集」
     - 核心方法：
       1. cursor.fetchall(): 获取所有结果（返回列表，每个元素是元组，如 [(1, '张三'), (2, '李四')]）；
       2. cursor.fetchone(): 获取一条结果（返回元组，如 (1, '张三')，多次调用可遍历所有结果）；
       3. cursor.fetchmany(n): 获取前 n 条结果（返回列表）；
       4. cursor.column_names: 获取查询结果的列名（列表，如 ['id', 'name']）；
     - 解析技巧：将「列名 + 元组结果」转为字典（更易读），如 {'id': 1, 'name': '张三'}。
   ▶ DML（数据操作语言，如 INSERT/UPDATE/DELETE）：修改类操作，无「数据结果集」
     - 核心属性：
       1. cursor.rowcount: 返回受影响的行数（整数，如 INSERT 1 条返回 1，UPDATE 3 条返回 3）；
       2. cursor.lastrowid: INSERT 操作后，返回新增记录的自增 ID（仅对有自增主键的表有效）；
     - 解析技巧：通过 rowcount 判断操作是否生效，lastrowid 获取新增数据的主键。
4. 异常处理：
   - Error: mysql.connector 专属异常类，捕获所有数据库操作异常（如连接失败、SQL 语法错误）；
   - 推荐方式：try-except Error as e 捕获异常，返回友好提示。
"""


@tool
def list_sql_tables()->str:
    """
    查询当前库的所有可用的表！
    作用：为了模型识别数据库表名，方便后续的自定义数据库查询
    :return: 有表：可用的表有：表1，表2，表3...   没有表：当前数据库没有可用的表    出现异常：查询异常信息
    """
    # 埋点：告诉前端数据库查询开始
    monitor.report_tool(tool_name="数据库表名查询工具",args={})
    #  加载数据库信息配置
    config = get_db_config()

    # 1.创建一个链接
    # 2.创建cursor
    # 3.cursor执行sql语句
    # 4.cursor获取返回结果
    # 5.释放资源和cursor资源
    # 确保要捕捉异常信息，返回异常提示，避免直接报错
    try:
        # 确保资源使用完一定释放 with
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                # 捕捉执行结果
                tables = cursor.fetchall()
                if tables:
                    return f"可用的表有：{', '.join([table[0] for table in tables])}"
                else:
                    return "当前数据库没有可用的表"
    except Error as e:
        return f"查询异常信息：{e}"


@tool
def get_table_data(table_name) -> str:
    """
    查询指定表的数据！当前工具调用之前，必须调用list_sql_tables完成表名的校验
    此工具的作用： 1.可以完成单表数据的查询 2.可以为多表查询提供结果信息（列名、数据格式）
    :param table_name: 表名
    :return: csv格式的数据
                  例如：id,name,age/n
                       1,张三,18/n
                       2,李四,19/n
                       .....最多查询100条
    """
    # 埋点：告诉前端数据库查询开始
    monitor.report_tool(tool_name="数据库表数据查询工具", args={"table_name": table_name})
    #  加载数据库信息配置
    config = get_db_config()

    # 1.创建一个链接
    # 2.创建cursor
    # 3.cursor执行sql语句
    # 4.cursor获取返回结果
    # 5.释放资源和cursor资源
    # 确保要捕捉异常信息，返回异常提示，避免直接报错
    try:
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 100")
                # 获取列信息
                # description => [(id,列长度，。。。)，(name,列长度，。。。)，...]
                # 若查询没有结果，description为none
                description = cursor.description
                if not description:
                    return f"表{table_name}中没有数据！"
                columns = [desc[0] for desc in description]
                # 获取表数据
                rows = cursor.fetchall()
                results = [",".join(map(str, row)) for row in rows]

                header_str = ",".join(columns)
                data_str = "\n".join(results)
                return f"{header_str}\n{data_str}"

    except Error as e:
        return f"查询异常信息：{e}"


@tool
def execute_sql_query(query) -> str:
    """
    执行自定义查询SQL语句！
    :param table_name: 表名
    :return: csv格式的数据
                  例如：id,name,age/n
                       1,张三,18/n
                       2,李四,19/n
                       .....最多查询100条
    """
    # 埋点：告诉前端数据库查询开始
    monitor.report_tool(tool_name="数据库执行SQL工具", args={"query": query})
    #  加载数据库信息配置
    config = get_db_config()

    # 1.创建一个链接
    # 2.创建cursor
    # 3.cursor执行sql语句
    # 4.cursor获取返回结果
    # 5.释放资源和cursor资源
    # 确保要捕捉异常信息，返回异常提示，避免直接报错
    try:
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute(query)
                # 获取列信息
                # description => [(id,列长度，。。。)，(name,列长度，。。。)，...]
                # 若查询没有结果，description为none
                description = cursor.description
                if not description:
                    return f"查询自定义SQL语句：{query} 没有结果！"
                columns = [desc[0] for desc in description]
                # 获取表数据
                rows = cursor.fetchall()
                results = [",".join(map(str, row)) for row in rows]

                header_str = ",".join(columns)
                data_str = "\n".join(results)
                return f"{header_str}\n{data_str}"

    except Error as e:
        return f"查询异常信息：{e}"


# if __name__ == '__main__':
#     print(list_sql_tables())


