# 文档重要性论证

虫情预警的价值取决于依据能否被复核。文档失真会直接改变处置：把列表 total 当全量会漏统计；忽略置信度 0–1 校验会让低质量识别进入用药分支；漏写 kb_missing 会诱导对未知害虫用药。农技专家需要从 sources 追溯知识库条目，否则 6 部分建议卡无法审计；运维缺少环境变量与降级说明，会把 LLM 401 误判为系统故障。新人若无 ADR 与架构图，改动评分权重或分支优先级会破坏可解释性。因此本项目把 README、API、ADR、部署与变更记录作为交付物，并用 check_docs 与 AI 一致性抽查保证文档与代码同步——文档不是附件，而是虫情闭环可追责的一环。

> 字数：197 个中文字符（不含标点/空格/换行；统计方法见 `scripts/check_docs.py --verbose` 与 `evidence/docs/ai-consistency.md` 附录），满足“≤300 字”要求。
> 相关材料：[README](../README.md)、[docs/API.md](API.md)、[docs/READERS.md](READERS.md)、[evidence/docs/ai-consistency.md](../evidence/docs/ai-consistency.md)。
