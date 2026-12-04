"""
已经有两个模块：
    - long_term.py：负责将用户记忆保存到 Redis，以及从 Redis 查询记忆。
    - memory_schema.py：规定长期记忆的数据结构。
但是，Agent 不能仅凭这两个模块就自动调用 Redis。

我们需要把 Redis 的读写函数封装成 Agent 能够识别和调用的工具。

这就是 memory_tools.py 的作用。
"""

"""
短期记忆（Redis 持久化版）和长期记忆的管理方式不同。
P04 中，短期记忆通过 LangGraph 的 Checkpointer 机制管理，不需要 Agent 主动调用工具；长期记忆则通过 Agent 工具进行读写。
"""

### 1. 导入依赖
from langchain.tools import tool
from langchain_core.runnables import RunnableConfig
from memory.long_term import get_user_memory, save_user_memory  #限定配置文件config的类型
from schemas.memory_schema import UserMemory    # 长期记忆的保存模板

from pydantic import ValidationError


### 2. 定义查询用户长期记忆的工具
@tool
def search_user_memory(config: RunnableConfig) -> dict:
    #agent.invoke(..., config=...)把配置传进去，工具执行时由框架自动注入
    #RunnableConfig 是 LangChain 专门定义的运行时配置类型，能够表达框架支持的配置项，并提供类型提示。
    """
    根据当前用户 ID 查询用户保存的长期记忆。
    user_id 从 Agent 的运行时配置中获取。
    """
    user_id = config["configurable"]["user_id"]     #⭐从config配置文件字典中获取用户id
    print("查询工具获取到的 user_id：", user_id)

    memory = get_user_memory(user_id)   #调用long_term.py中查询长期记忆的函数
    print("查询工具从 Redis 读取到的记忆：", memory)
    return memory                 #⭐long_term文件中读取用户长期记忆的函数
    """
    1、用户请求时，已经有 user_id，如用户上传的数据：
        {
        "user_id": "user001",
        "thread_id": "session001",
        "message": "你知道我叫什么吗？"
        }
    2、API 把 user_id 放进 Agent 的运行时配置
        config = {
                "configurable": {
                            "thread_id": request.thread_id,
                            "user_id": request.user_id
                                }
                }
    
        result = agent.invoke(
            {"messages": [request.message]},
            config=config
        )
    3、工具通过 config 获取 user_id
        user_id = config["configurable"]["user_id"]
    """


### 3. 定义保存用户长期记忆的工具
@tool
def save_user_memory_tool(memory: dict, config: RunnableConfig) -> str:
    #⭐通过此"函数签名"，大模型确定要从用于自然语言中取出长期记忆，并保存为字典的格式(详见Langchain P72)
    """
    根据当前用户 ID 保存用户的长期记忆。
    user_id 从 Agent 的运行时配置中获取。
    memory：需要保存的用户资料。
    """

    ### 4. ⭐⭐使用 UserMemory 校验数据
    try:
        validated_memory = UserMemory.model_validate(memory)
        # 将 Agent 提供的字典按照 UserMemory 定义的数据结构进行校验。

        """
        ⭐⭐⭐模板类.model_validate(被校验的)
        .model_validate() 是干啥的？
            Pydantic（V2版）提供的数据校验与清洗方法。
            把传进来的字典，按照定义的 Class 模板进行校验，
            最后生成一个标准的 Pydantic 对象。
    
        核心作用：
            1、校验字段：Class 里没有定义的字段会被拒绝。
            2、类型校验：数据类型不符合要求时，会产生校验错误。
            3、默认值：没有传入的字段使用 Class 中定义的默认值。
    
        ⭐⭐⭐model_dump(exclude_none=True)
            将校验后的 Pydantic 对象转换成字典。
            exclude_none=True 表示排除值为 None 的字段。
        """
    except ValidationError as e:
        # 新增：如果字段不合法或数据类型不符合要求，返回校验错误。
        return f"长期记忆保存失败，数据校验不通过：{e}"
        # exclude_none=True：不保存值为 None 的字段。

    ### 5. 将校验后的数据转换成字典
    memory_data = validated_memory.model_dump(exclude_none=True)

    # 避免没有任何有效记忆内容时执行 Redis 写入。
    if not memory_data:
        return "长期记忆保存失败：没有需要保存的有效资料。"

    ### 6. 保存到 Redis
    user_id = config["configurable"]["user_id"]

    save_user_memory(user_id, memory_data)
    # ⭐调用 long_term.py 中的保存用户长期记忆函数。

    return "用户长期记忆保存成功。"


"""
    agent.py
Agent 根据用户需求决定是否调用工具
            ↓
    memory_tools.py
将查询和保存函数封装成 Agent 工具
            ↓
    long_term.py
    执行 Redis 数据读写
            ↓
         Redis
    实际保存用户长期记忆
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
两种记忆机制对比
对比项                     短期记忆               长期记忆
实现机制                        RedisSaver         Redis Hash
管理者                     LangGraph          我们自己编写的代码
是否注册工具                  不需要                需要
是否需要Agent主动决定读写     不需要                需要
标识                          thread_id          user_id
主要作用                        保存会话上下文            保存跨会话的用户资料

短期记忆是 LangGraph 提供的状态管理能力，长期记忆是我们通过工具赋予 Agent 的外部数据读写能力。
所以，只有两个工具是合理的，不需要再为短期记忆注册工具。
"""