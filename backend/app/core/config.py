from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = PROJECT_DIR / "data"
MODELS_DIR = PROJECT_DIR / "models"
EXPERIMENTS_DIR = PROJECT_DIR / "experiments"

# 大模型厂商预设：全部兼容 OpenAI 协议，改 LLM_PROVIDER 即可切换
LLM_PRESETS = {
    "qwen": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
    "qwen-intl": {"base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
    "deepseek": {"base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "zhipu": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4-flash"},
    "moonshot": {"base_url": "https://api.moonshot.cn/v1", "model": "moonshot-v1-8k"},
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_DIR / ".env", extra="ignore")

    data_mode: str = "mock"  # mock：样例库；real：真实数据集
    jwt_secret: str = "change-me-in-production"
    jwt_expire_days: int = 7
    llm_provider: str = "qwen"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    geo_api_key: str | None = None
    allow_origins: str = "http://localhost:5174,http://127.0.0.1:5174,http://localhost:5173,http://127.0.0.1:5173"

    @property
    def db_path(self) -> Path:
        name = "sample.db" if self.data_mode == "mock" else "app.db"
        path = DATA_DIR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def llm_preset(self) -> dict:
        preset = LLM_PRESETS.get(self.llm_provider, LLM_PRESETS["qwen"])
        return {
            "base_url": self.llm_base_url or preset["base_url"],
            "model": self.llm_model or preset["model"],
        }


settings = Settings()
