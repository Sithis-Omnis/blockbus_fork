# Parallel / multi-IO examples

## Parallel brainstorm + critique

```yaml
version: 1
steps:
  - input.normalize: {}

  - flow.parallel:
      mode: threads
      max_workers: 2
      branches:
        ideas:
          steps:
            - llm.prompt:
                template: "Donne 5 idées: {{input.text}}"
                out: { text: vars.parallel_ideas }
          export:
            vars.parallel_ideas: vars.parallel_ideas
        critic:
          steps:
            - llm.prompt:
                template: "Critique le sujet: {{input.text}}"
                out: { text: vars.parallel_critic }
          export:
            vars.parallel_critic: vars.parallel_critic

  - llm.prompt:
      template: |
        Combine:
        IDEES:
        {{vars.parallel.ideas.env.vars.parallel_ideas}}

        CRITIQUE:
        {{vars.parallel.critic.env.vars.parallel_critic}}

        Réponse finale:
      out:
        text: output.text

  - output.text: {}
```

Note: core execution is deterministic: branches are executed sequentially with isolated env snapshots.
`mode: threads` is accepted for compatibility but ignored by the core runtime (a warning event is emitted).
