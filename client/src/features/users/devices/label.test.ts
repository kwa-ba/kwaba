import { describe, expect, it } from "vitest";
import { deviceName } from "./label";

describe("deviceName", () => {
  it("prefers the model sent by the app", () => {
    expect(deviceName({ device_name: "Pixel 7", browser: "", operating_system: "Android" })).toBe("Pixel 7");
  });

  it("joins browser and system", () => {
    expect(deviceName({ device_name: "", browser: "Chrome", operating_system: "Windows" })).toBe("Chrome · Windows");
  });

  it("stays empty when nothing is known", () => {
    expect(deviceName({ device_name: "", browser: "", operating_system: "" })).toBe("");
  });
});
