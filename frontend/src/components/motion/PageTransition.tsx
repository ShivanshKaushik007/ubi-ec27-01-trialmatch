import React from "react";
import { motion } from "framer-motion";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

/** Subtle vertical settle for route transitions without delaying coordinator tasks. */
export const PageTransition: React.FC<{
  routeKey: string;
  children: React.ReactNode;
}> = ({ routeKey, children }) => (
  <motion.div
    key={routeKey}
    initial={{ opacity: 0, y: 6 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: DURATION.page, ease: EASE_CLINICAL }}
  >
    {children}
  </motion.div>
);
