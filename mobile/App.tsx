import { NavigationContainer, DefaultTheme } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { StatusBar } from "expo-status-bar";
import React from "react";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { AgentScreen } from "./src/screens/AgentScreen";
import type { RootStackParamList } from "./src/screens/navigationTypes";
import { TasksScreen } from "./src/screens/TasksScreen";

const Stack = createNativeStackNavigator<RootStackParamList>();

const NavTheme = {
  ...DefaultTheme,
  dark: true,
  colors: {
    ...DefaultTheme.colors,
    background: "#0B0F19",
    card: "#0B0F19",
    text: "#F9FAFB",
    border: "#1F2937",
    primary: "#3B82F6",
    notification: "#EF4444",
  },
};

export default function App(): React.JSX.Element {
  return (
    <SafeAreaProvider>
      <NavigationContainer theme={NavTheme}>
        <StatusBar style="light" />
        <Stack.Navigator
          initialRouteName="Tasks"
          screenOptions={{ headerShown: false, contentStyle: { backgroundColor: "#0B0F19" } }}
        >
          <Stack.Screen name="Tasks" component={TasksScreen} />
          <Stack.Screen name="Agent" component={AgentScreen} />
        </Stack.Navigator>
      </NavigationContainer>
    </SafeAreaProvider>
  );
}
