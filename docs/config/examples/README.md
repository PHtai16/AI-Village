# Ví dụ Cấu hình Provider & Multi-Connection (`P17.02`)

Thư mục này chứa các tệp cấu hình mẫu không chứa bí mật cho Engine chính `antigravity` và các kết nối API tùy chọn mở rộng theo chuẩn `EngineConnectionRef`.

## 1. Danh sách tệp mẫu

| Tệp cấu hình | Mục đích | Trạng thái adapter hiện tại |
|---|---|---|
| `connections.antigravity-default.yaml` | Engine mặc định qua Antigravity CLI cục bộ, không cần API key | Đã kiểm chứng live (`antigravity_cli`) |
| `connections.gemini-multi-key.yaml` | Hai kết nối Gemini tách project và quota qua `env:GEMINI_API_KEY_PRIMARY` và `env:GEMINI_API_KEY_SECONDARY` | Đã kiểm chứng unit và contract (`gemini_api`), cần biến môi trường để chạy live |
| `connections.multi-provider-optional.yaml` | Kết hợp Antigravity mặc định cùng các kết nối tùy chọn Gemini, OpenAI và Ollama (`enabled: false`) | Adapter `openai_api` và `ollama_local` là mẫu cấu hình mở rộng tùy chọn cho giai đoạn sau |

## 2. Quy tắc bảo mật `credential_ref`

- Tuyệt đối không ghi trực tiếp API key, token, mật khẩu hay URL chứa query bí mật vào tệp YAML hoặc JSON.
- Trường `credential_ref` chỉ được phép giữ tham chiếu dạng `env:TEN_BIEN_MOI_TRUONG`, ví dụ `env:GEMINI_API_KEY_PRIMARY`.
- Khi chạy thực tế, đặt giá trị thật trong tệp `.env` cục bộ ngoài phạm vi Git hoặc trong biến môi trường hệ điều hành rồi đăng ký kết nối qua `POST /api/v1/providers/connections` hoặc giao diện `System -> Tài nguyên & Kết nối -> Provider & BYOK`.
