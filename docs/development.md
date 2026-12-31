# Development branch guide

Use **Gas reactor** for the primary condition. Under **Advanced**, enter additional temperature and pressure pairs such as `1200, 2` on separate lines. Each pair adds a gas reactor in K and bar to a single mechanism with shared feed and termination criteria. Generate input and review the editor before running. Blank kinetics families use the default set. Enter explicit upstream family names to select a list. The engine checks those names.

**Save project** preserves both forms and the editor independently in a JSON .rmgproj document. **Open project** restores them without running Python. The editor remains authoritative. Regeneration replaces manual edits after confirmation. Engine choice, external files, run folders and results are separate. Run only trusted inputs.

**Compare runs** opens two saved folders and compares exact CHEMKIN species labels and equation strings with duplicate counts. Renumbering can produce differences. Equal equations can have different rates. Check both logs for completion.

Use **Save comparison report** to export the displayed results as text. Advanced cases still need upstream scientific validation.
