# Texture Streaming Initialization Order

## Upstream status

Absorbed by the locked Godot 4.8 beta 3 base
`c51ff06e8836a70ea905701c081bf94124dcd6ce`. This topic remains registered for
historical provenance and its initialization-order verifier, but has no active
personal patch. The former commit had become a comment-only change and was
removed from the local personal stack during the 2026-11-13 review fixes.

## Behavior contract

`modules/texture_streaming/register_types.cpp` calls
`TextureStreaming::register_project_settings()` at
`MODULE_INITIALIZATION_LEVEL_CORE`, before renderer initialization. Settings are
not registered by `RenderingServer::init()` or deferred until scene initialization.
Builds without the module do not expose its settings.

## Source and dependencies

The upstream base implements this behavior. Current active source identities are
recorded in `customizations/stack.lock.json`; an absent topic entry is intentional.
There are no personal topic dependencies.

## Conflict guidance

Do not restore the retired comment-only patch. Preserve the ordering guarantee:
ProjectSettings exists before registration, and registration precedes Forward
renderer setting reads. Reassess upstream lifecycle changes at the next update.

## Verification

Run `customizations/scripts/verify-topic.ps1 -Topic runtime.texture-streaming-init-order`
explicitly: inactive topics are not automatically run by `verify-stack -RunTests`.
The source check covers core registration in test and application startup paths;
Forward+ and Mobile startup without missing-setting warnings remain separate
runtime checks.
