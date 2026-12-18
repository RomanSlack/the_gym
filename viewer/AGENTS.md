# Gym viewer simulation checks

**Simulation detail follows what the camera can resolve.** For every moving feature, identify its anchors, forces and quantities that must survive a change of scale. Estimate projected error in pixels over time, including parallax, shadows and reflections. Use a cheaper approximation only while its errors stay below the visible threshold. Add the missing degrees of freedom as they resolve. Keep object identity, time, contacts and bulk motion continuous through both directions of travel. Camera distance must never restart a simulation or move a physical anchor.

### Simulation level of detail

Treat motion as part of scale consistency. For example, a tree silhouette may be represented by a bending centreline until branch movement spans pixels. At closer range rotate the stem sections with the local tangent, flex branches about their attachments and carry the bark with the wood. The roots stay fixed at every scale. Near a waterfall retain the incoming discharge and bed contacts while resolving recirculation, spray trajectories and transport of surface foam. Increasing texture resolution alone cannot fix the path of an object.

1. Choose the simplest model that reproduces the visible motion. For a small displacement normal to the view, estimate pixels as focal length in pixels times displacement in metres divided by depth in metres. Include zoom and output size. Check cumulative drift over the shot, since subpixel errors can accumulate.
2. Keep world state independent of the observer. Derive finer motion from the same parent state, time and stable keys. Blend residual motion over an overlap. For a stateful solver, preserve boundary flux, momentum and phase through refinement and restriction. Avoid double-counting during the overlap.
3. Record fixed-camera clips up close and far away, then cross the transition in both directions with the same seed and timeline. Check anchor drift, contact gaps, velocity jumps, lighting and reflections. Compare against a real sequence or measured constraint at each scale. Report screen error and GPU p99 at both ends and during the transition. Record any unresolved approximation and where it becomes visible.

Use the fixed pine_bark and forest_edge views, then approach the same tree. For water compare falls_crest, plunge_pool and gorge_falls. For vegetation compare roof_meadow and forest_edge in the same daylight. Save matched before and after clips, record the measured change in experiments.jsonl and use the engine GPU lock. Keep evaluation images out of the renderer.
