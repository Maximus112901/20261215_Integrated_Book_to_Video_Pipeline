"""The closed list of silhouette traits (root ADR 0010). Each one is a shape that the code can draw
in flat black, so a trait with no shape is not here. A prop is a trait that a suspect carries."""

BUILD_TRAITS = ("tall", "short", "broad", "slim")
PROP_TRAITS = ("hat", "cane", "bag", "umbrella")
OTHER_TRAITS = ("left_hand", "long_coat")
TRAITS = (*BUILD_TRAITS, *PROP_TRAITS, *OTHER_TRAITS)
