
### 1. 导入依赖
from fastapi import APIRouter
from agents.agent import get_agent
from schemas.chat_schema import ChatRequest


### 2. 创建路由对象
router = APIRouter(
    tags=["AI聊天"]
)
#APIRouter的核心用途——把路由拆分到不同文件
#创建 router后，路由函数就可以写在其他文件（如主应用app写在main.py文件中，而路由函数写在chat.py）里了，并用 @router 装饰。

### 3. 定义聊天接口
@router.get("/")
def hello():
    return "welcome, 请访问[http://127.0.0.1:8000/docs]"

@router.post("/chat",summary="发起聊天")
def chat(request: ChatRequest):     # ChatRequest上传格式：user_id、thread_id、message
    #⭐request是先经过 FastAPI 和 Pydantic 的解析、校验，然后转换成 ChatRequest 对象，才传入 chat() 函数

    ### 4. 组合用户 ID 和会话 ID
    checkpoint_thread_id = f"{request.user_id}:{request.thread_id}"
    # checkpoint_thread_id：决定读取哪一份短期记忆。
    # user_id：决定读取哪一份长期记忆。

    # ⭐⭐短期记忆持久化通过配置检查点来实现，长期记忆通过定义工具传给Agent来实现

    ### 5. 获取 Agent
    with get_agent() as agent:
        ### 6. 调用 Agent
        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": request.message      #request为ChatRequest对象
                    }
                ]
            },
            config={
            #⭐⭐⭐同时实现短期记忆和长期记忆的 Agent 中，config 需要传入两个记忆的标识：
                "configurable": {
                    "thread_id": checkpoint_thread_id,      # thread_id区分短期会话
                    "user_id": request.user_id              # user_id区分长期记忆所属用户
                }
            }
        )
        """
        agent.invoke() 是调用 Agent、执行一次任务的入口方法
        它主要有两个参数：输入数据和运行配置。
            第一个参数：Agent 输入数据
                {
                "messages": [
                                {
                                "role": "user",
                                "content": "我叫小王，我喜欢羽毛球。"
                                }
                            ]
                }
            第二个参数：config 运行配置
                config={
                        "configurable": {
                                    "thread_id": checkpoint_thread_id,
                                    "user_id": request.user_id
                                    }
                        }
        ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
                thread_id作用：告诉 Checkpointer 当前操作哪个会话。
                user_id作用：告诉长期记忆工具当前是哪一个用户。
        两个参数的区别
        对比项	        第一个参数	     第二个参数
        参数名称	        input	         config
        主要作用	        提供用户输入	     提供运行配置
        典型内容	        messages	     thread_id、user_id
        使用者	        Agent	        Checkpointer、Tool 等
        是否保存用户消息	作为 Agent 输入	 不负责保存消息
        """

        print("Agent 完整返回结果：", result["messages"])

        ### 7. 返回 AI 回复
        return {
            "answer": result["messages"][-1].content
        }

"""
客户端发送 POST /chat
        │
        ▼
FastAPI 接收 JSON
        │
        ▼
ChatRequest 校验数据
        │
        ▼
chat() 获取 user_id、message 和 thread_id
        │
        ▼
get_agent() 获取 Agent
        │
        ▼
agent.invoke()
        │
        ├── RedisSaver 恢复短期记忆
        │
        ├── Agent 根据需要调用长期记忆工具
        │
        └── LLM 生成回答
        │
        ▼
返回 JSON 响应
"""


