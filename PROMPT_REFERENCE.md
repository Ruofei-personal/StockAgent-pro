# Prompt模板系统参考文档

## 概述

Prompt模板系统集中管理所有LLM提示词，使用Python的`string.Template`进行变量替换，使prompt更加模块化、易于维护和优化。

## 系统架构

### 1. PromptTemplates类

包含所有预定义的prompt模板，使用`string.Template`语法：

```python
@dataclass
class PromptTemplates:
    SENTIMENT_ANALYSIS = Template(
        "判定文本的情绪（positive/neutral/negative）并给出置信度0~1。只返回JSON。文本：$text"
    )
    # ... 其他模板
```

### 2. PromptManager类

提供统一的prompt获取接口，处理参数替换和默认值：

```python
class PromptManager:
    def get_sentiment_prompt(self, text: str) -> str:
        return self.templates.SENTIMENT_ANALYSIS.substitute(text=text)
```

### 3. 向后兼容函数

为了保持向后兼容，提供直接的函数接口：

```python
def get_sentiment_prompt(text: str) -> str:
    return prompt_manager.get_sentiment_prompt(text)
```

## 可用的Prompt模板

### 1. 情感分析 (`SENTIMENT_ANALYSIS`)

**用途**: 分析文本的情感倾向

**参数**: 
- `$text` - 待分析的文本

**示例**:
```python
prompt = prompt_manager.get_sentiment_prompt("Nvidia发布新AI芯片")
```

**输出**: 返回JSON格式的情感分析结果

**使用位置**: 
- `src/analysis/llm_client.py` - `analyze_sentiment()` 函数
- `src/core/poller.py` - 新闻监控循环中分析新闻情感

### 2. 价值筛选 (`VALUE_SCREENING`)

**用途**: 判断信息是否具有投资价值

**参数**:
- `$text` - 待筛选的信息

**示例**:
```python
prompt = prompt_manager.get_value_screening_prompt("微软季度财报超预期")
```

**输出**: 返回包含keep、value_score、category、reasons的JSON

**使用位置**:
- `src/analysis/llm_client.py` - `value_screen()` 函数
- `src/core/poller.py` - 新闻监控循环中筛选有价值的新闻

### 3. 快速判断 (`QUICK_JUDGE`)

**用途**: 生成简洁的投资建议

**参数**:
- `$context` - 投资上下文信息

**示例**:
```python
context = {"type": "earnings", "ticker": "MSFT", "revenue": "500亿美元"}
prompt = prompt_manager.get_quick_judge_prompt(context)
```

**输出**: 中文投资建议

**使用位置**:
- `src/analysis/llm_client.py` - `quick_judge()` 函数
- `src/core/worker.py` - 生成投资建议通知

### 4. DeepResearch中文报告 (`DEEP_RESEARCH_CHINESE`)

**用途**: 生成详细的股票分析报告

**参数**:
- `$ticker` - 股票代码
- `$evidence_summary` - 证据摘要

**示例**:
```python
prompt = prompt_manager.get_deep_research_prompt("NVDA", evidence_summary)
```

**输出**: 详细的中文分析报告

**使用位置**:
- `src/analysis/llm_client.py` - `deep_research_chinese()` 函数
- `src/core/worker.py` - 处理DeepResearch任务

### 5. 简化版DeepResearch (`DEEP_RESEARCH_SIMPLE`)

**用途**: 生成简洁的分析简报（用于测试）

**参数**:
- `$ticker` - 股票代码
- `$evidence_summary` - 证据摘要

**示例**:
```python
prompt = prompt_manager.get_deep_research_prompt("NVDA", evidence_summary, simple=True)
```

**输出**: 简洁的JSON格式分析

**使用位置**: 测试和开发环境

## 使用方法

### 1. 基本使用

```python
from src.utils.prompts import prompt_manager

# 获取情感分析prompt
sentiment_prompt = prompt_manager.get_sentiment_prompt("分析文本")

# 获取DeepResearch prompt
deep_prompt = prompt_manager.get_deep_research_prompt("NVDA", "证据摘要")
```

### 2. 向后兼容使用

```python
from src.utils.prompts import get_sentiment_prompt, get_deep_research_prompt

# 直接函数调用
sentiment_prompt = get_sentiment_prompt("分析文本")
deep_prompt = get_deep_research_prompt("NVDA", "证据摘要")
```

### 3. DeepResearch模板选择

```python
# 使用完整版模板（生产环境）
full_prompt = prompt_manager.get_deep_research_prompt("NVDA", evidence, simple=False)

# 使用简化版模板（测试环境）
simple_prompt = prompt_manager.get_deep_research_prompt("NVDA", evidence, simple=True)
```

## 模板语法

使用Python的`string.Template`语法：

- `$variable` - 基本变量替换
- `${variable}` - 带花括号的变量替换（推荐）
- `$$` - 转义美元符号

## 优势

1. **集中管理**: 所有prompt在一个地方
2. **易于维护**: 修改prompt不需要修改业务逻辑
3. **类型安全**: 使用类型提示确保参数正确
4. **向后兼容**: 保持原有接口不变
5. **模块化**: 按功能分类组织prompt
6. **可扩展**: 易于添加新的prompt模板

## 测试

运行测试脚本验证prompt模板系统：

```bash
python test_prompts.py
```

## 扩展新模板

要添加新的prompt模板：

1. 在`PromptTemplates`类中添加新模板
2. 在`PromptManager`类中添加对应的方法
3. 在向后兼容函数中添加对应函数
4. 更新测试脚本

```python
# 1. 添加模板
NEW_TEMPLATE = Template("你的prompt模板，使用$variable语法")

# 2. 添加管理器方法
def get_new_template_prompt(self, param: str) -> str:
    return self.templates.NEW_TEMPLATE.substitute(param=param)

# 3. 添加向后兼容函数
def get_new_template_prompt(param: str) -> str:
    return prompt_manager.get_new_template_prompt(param)
```

## 最佳实践

1. **使用描述性变量名**: `$ticker` 而不是 `$t`
2. **保持一致性**: 相似功能的prompt使用相似的结构
3. **文档化**: 为每个模板添加清晰的注释
4. **测试覆盖**: 确保所有模板都能正确工作
5. **只保留必要的模板**: 删除未使用的模板，保持代码简洁

## 当前状态

**已集成到生产代码的Prompt (4个)**:
- 情感分析 - 新闻监控系统
- 价值筛选 - 新闻筛选系统  
- 快速判断 - 通知系统
- DeepResearch中文报告 - 深度研究系统

**测试用Prompt (1个)**:
- 简化版DeepResearch - 测试和开发环境

