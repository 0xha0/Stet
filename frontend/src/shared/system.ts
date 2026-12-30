/** Whether the browser runs on this system: its paths and keys are written its own way. */
export const runsOn = (system: "Windows" | "Mac") => navigator.userAgent.includes(system);
